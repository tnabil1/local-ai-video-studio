import json
import time
from pathlib import Path

from app.db import Job, init_db, session
from app.media import validate_video

BASE = {"prompt": "Un petit crayon jaune se dispute avec une gomme rose.", "mode": "rapide",
        "resolution": "768x448", "duration_s": 1.0}


def wait_status(client, job_id, statuses, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get(f"/api/generations/{job_id}").json()
        if j["status"] in statuses:
            return j
        time.sleep(0.1)
    raise AssertionError(f"statut attendu {statuses}, obtenu {j['status']}")


def test_health_presets_models(make_client):
    c, _ = make_client()
    assert c.get("/api/health").json()["status"] == "ok"
    p = c.get("/api/presets").json()
    assert {m["id"] for m in p["models"]} == {"ltx25", "wan22"}
    assert {x["id"] for x in p["models"][0]["modes"]} == {"rapide", "standard"}
    m = c.get("/api/models").json()
    assert len(m["models"]) >= 8 and all(x["status"] == "missing" for x in m["models"])
    assert m["capabilities"]["features"]["wan22:qualite"] is True  # moteur de test
    assert "gpu" in c.get("/api/system").json()


def test_estimate_endpoint(make_client):
    c, _ = make_client()
    e = c.post("/api/estimate", json={**BASE, "mode": "standard", "resolution": "1280x704", "duration_s": 5}).json()
    assert e["frames"] == 121 and e["width"] == 1280 and e["seconds"] > 0


def test_generation_end_to_end(make_client):
    c, eng = make_client()
    r = c.post("/api/generations", json=BASE)
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["status"] in ("queued", "running") and job["estimate"]["frames"] == 25
    done = wait_status(c, job["id"], {"succeeded", "failed"})
    assert done["status"] == "succeeded", done["error"]
    assert done["progress"] == 1.0
    res = done["result"]
    assert res["media"]["width"] == 768 and res["media"]["audio"]
    v = c.get(res["video_url"])
    assert v.status_code == 200 and v.headers["content-type"] == "video/mp4" and len(v.content) > 1000
    assert validate_video(Path(res["video_path"]))["duration_s"] > 0.9
    assert Path(res["video_path"]).with_name("workflow.json").is_file()


def test_standard_two_pass(make_client):
    c, eng = make_client()
    job = c.post("/api/generations", json={**BASE, "mode": "standard", "resolution": "1024x576"}).json()
    done = wait_status(c, job["id"], {"succeeded", "failed"})
    assert done["status"] == "succeeded", done["error"]
    assert "35" in eng.runs[-1] and done["result"]["media"]["width"] == 1024


def test_dialogue_job_with_subtitles(make_client):
    c, eng = make_client()
    body = {**BASE, "audio_mode": "dialogue", "voices": {"robot": "voix aiguë", "hibou": "voix grave"},
            "dialogue": [{"character": "robot", "text": "Bonjour !"}, {"character": "hibou", "text": "Bonsoir."}]}
    job = c.post("/api/generations", json=body).json()
    done = wait_status(c, job["id"], {"succeeded", "failed"})
    assert done["status"] == "succeeded", done["error"]
    assert len(done["result"]["dialogue"]) == 2
    srt = c.get(done["result"]["subtitles_url"])
    assert srt.status_code == 200 and "Bonjour !" in srt.text and "-->" in srt.text
    wf = eng.runs[-1]
    assert wf["40"]["inputs"]["audio"].startswith("lais_")


def test_queue_is_sequential_and_cancel(make_client):
    c, eng = make_client(step_delay=0.3)
    a = c.post("/api/generations", json=BASE).json()
    b = c.post("/api/generations", json=BASE).json()
    wait_status(c, a["id"], {"running"})
    jb = c.get(f"/api/generations/{b['id']}").json()
    assert jb["status"] == "queued" and jb["queue_position"] == 1  # jamais deux tâches GPU en même temps
    assert c.post(f"/api/generations/{b['id']}/cancel").json()["result"] == "cancelled"
    assert c.post(f"/api/generations/{a['id']}/cancel").json()["result"] == "cancelling"
    assert wait_status(c, a["id"], {"cancelled", "succeeded"})["status"] == "cancelled"
    assert c.get(f"/api/generations/{b['id']}").json()["status"] == "cancelled"


def test_failure_then_retry(make_client):
    c, eng = make_client(fail=True)
    job = c.post("/api/generations", json=BASE).json()
    failed = wait_status(c, job["id"], {"failed", "succeeded"})
    assert failed["status"] == "failed" and "simulé" in failed["error"]
    eng.fail = False
    r = c.post(f"/api/generations/{job['id']}/retry")
    assert r.status_code == 201
    assert wait_status(c, r.json()["id"], {"succeeded", "failed"})["status"] == "succeeded"
    assert c.post(f"/api/generations/{r.json()['id']}/retry").status_code == 409


def test_interrupted_jobs_recovered_at_startup(make_client, tmp_path, monkeypatch):
    from app.config import get_settings
    db_path = tmp_path / "studio_recover.db"
    monkeypatch.setenv("LAIS_DB_PATH", str(db_path))
    get_settings.cache_clear()
    init_db()
    with session() as db:
        db.add(Job(id="j-crash", title="t", status="running", progress=0.4, params_json=json.dumps(BASE)))
        db.commit()
    from fastapi.testclient import TestClient
    from app.engines.fake import FakeEngine
    from app.main import create_app
    with TestClient(create_app(engine=FakeEngine())) as c:
        j = c.get("/api/generations/j-crash").json()
        assert j["status"] == "interrupted" and "Réessayer" in j["message"]


def test_websocket_events(make_client):
    c, _ = make_client()
    with c.websocket_connect("/ws") as ws:
        assert ws.receive_json()["type"] == "hello"
        job = c.post("/api/generations", json=BASE).json()
        seen = set()
        t0 = time.time()
        while time.time() - t0 < 30:
            ev = ws.receive_json()
            if ev["type"] == "job" and ev["job"]["id"] == job["id"]:
                seen.add(ev["job"]["status"])
                if ev["job"]["status"] == "succeeded":
                    break
        assert {"running", "succeeded"} <= seen


def test_not_found_and_validation(make_client):
    c, _ = make_client()
    assert c.get("/api/generations/inconnu").status_code == 404
    assert c.post("/api/generations", json={**BASE, "resolution": "1x1"}).status_code == 422
    assert c.get("/api/generations?limit=5").status_code == 200


def test_wan_job_silent_then_music_and_ambience(make_client):
    c, eng = make_client()
    base = {"prompt": "A hedgehog in an enchanted forest.", "video_model": "wan22", "mode": "qualite",
            "resolution": "832x480", "audio_mode": "aucun", "duration_s": 2}
    silent = wait_status(c, c.post("/api/generations", json=base).json()["id"], {"succeeded", "failed"})
    assert silent["status"] == "succeeded", silent["error"]
    assert silent["result"]["media"]["audio"] == [] and silent["result"]["fps"] == 16
    assert silent["result"]["frames"] == 33 and silent["result"]["tracks"] == []
    full = {**base, "music": {"prompt": "gentle harp", "volume": 0.3}, "ambience": {"prompt": "forest birds", "volume": 0.5}}
    j = wait_status(c, c.post("/api/generations", json=full).json()["id"], {"succeeded", "failed"})
    assert j["status"] == "succeeded", j["error"]
    assert {t["id"] for t in j["result"]["tracks"]} == {"musique", "ambiance"}
    a = j["result"]["media"]["audio"][0]
    assert a["sample_rate"] == "48000" and a["channels"] == 2
    kinds = [next(n["class_type"] for n in wf.values() if n["class_type"].startswith("Save")) for wf in eng.runs[-3:]]
    assert kinds == ["SaveVideo", "SaveAudio", "SaveAudio"]


def test_remix_changes_volumes_without_regenerating(make_client):
    c, eng = make_client()
    body = {**BASE, "music": {"prompt": "cafe waltz", "volume": 0.3}}
    j = wait_status(c, c.post("/api/generations", json=body).json()["id"], {"succeeded", "failed"})
    assert j["status"] == "succeeded", j["error"]
    runs = len(eng.runs)
    r = c.post(f"/api/generations/{j['id']}/mix", json={"volumes": {"musique": 0.0, "son_video": 1.2}})
    assert r.status_code == 200, r.text
    res = r.json()["result"]
    assert {t["id"]: t["volume"] for t in res["tracks"]} == {"son_video": 1.2, "musique": 0.0}
    assert res["mix_version"] == 2 and res["video_url"].endswith("?v=2")
    assert len(eng.runs) == runs  # aucun nouveau calcul GPU
    assert c.get(res["video_url"]).status_code == 200
    assert c.post(f"/api/generations/{j['id']}/mix", json={"volumes": {"musique": 3}}).status_code == 422


def test_wan_dialogue_too_long_fails_cleanly(make_client):
    c, _ = make_client()
    lines = [{"character": "a", "text": "Bonjour"}] * 4  # 4 répliques simulées = 5,9 s > 5 s
    body = {"prompt": "Two friends talking in a park.", "video_model": "wan22", "mode": "qualite", "audio_mode": "dialogue",
            "voices": {"a": "voix douce"}, "dialogue": lines}
    j = wait_status(c, c.post("/api/generations", json=body).json()["id"], {"succeeded", "failed"})
    assert j["status"] == "failed" and "LTX-2.5" in j["error"]
