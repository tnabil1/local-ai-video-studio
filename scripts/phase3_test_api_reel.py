"""
LOCAL AI VIDEO STUDIO - Phase 3 : test réel du backend sur Windows.

Démarre l'API (uvicorn), vérifie les modèles, lance une génération « dialogue » par l'API,
suit la progression en direct par WebSocket, télécharge la vidéo, puis arrête l'API.
Rapport : reports/phase3_test_api.json
"""
import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

import httpx
import websockets

ROOT = Path(__file__).resolve().parent.parent
API = "http://127.0.0.1:8000"

JOB = {
    "title": "Test Phase 3 : le chat chef et la souris",
    "prompt": ("Stylized cinematic 3D animated film. A warm cozy Parisian restaurant kitchen at night, shiny copper pots, "
               "steam rising from a big soup pot, soft golden light. A plump orange cat chef wearing a tall white toque "
               "proudly holds a wooden spoon of soup toward a tiny grey mouse standing on the wooden counter. "
               "The cat speaks first, proud and theatrical, in French: \"Goûte-moi cette soupe, c'est la meilleure de tout Paris !\" "
               "Then the mouse tastes the soup, thinks for a second and answers shyly in French: "
               "\"Hmm... il manque un tout petit peu de fromage, chef.\" Expressive faces, clear mouth movements "
               "synchronized with the speech, slow camera push-in."),
    "mode": "standard", "aspect": "16:9", "resolution": "1280x704", "audio_mode": "dialogue",
    "voices": {
        "chat": "A plump middle-aged male cat chef, warm rich baritone voice, theatrical and proud, lively pace.",
        "souris": "A tiny young female mouse, soft high-pitched voice, shy but mischievous, quick pace.",
    },
    "dialogue": [
        {"character": "chat", "text": "Goûte-moi cette soupe, c'est la meilleure de tout Paris !"},
        {"character": "souris", "text": "Hmm... il manque un tout petit peu de fromage, chef."},
    ],
}


def p(msg):
    print(msg, flush=True)


async def follow(job_id: str) -> dict:
    last_step, last_pct = None, -1
    async with websockets.connect(API.replace("http", "ws") + "/ws", max_size=None) as ws:
        async with httpx.AsyncClient(base_url=API) as c:
            j = (await c.get(f"/api/generations/{job_id}")).json()
            if j["status"] in ("succeeded", "failed", "cancelled"):
                return j
        while True:
            ev = json.loads(await asyncio.wait_for(ws.recv(), timeout=900))
            if ev["type"] == "gpu":
                continue
            jid = ev.get("job_id") or ev.get("job", {}).get("id")
            if jid != job_id:
                continue
            job = ev.get("job") or {}
            step = ev.get("step") or job.get("step")
            pct = int(100 * (ev.get("progress") if "progress" in ev else job.get("progress", 0)))
            if step != last_step or pct >= last_pct + 10:
                p(f"   [{pct:3d} %] {step}")
                last_step, last_pct = step, pct
            if job.get("status") in ("succeeded", "failed", "cancelled"):
                return job


def main() -> int:
    log = open(ROOT / "logs" / "uvicorn_phase3_test.log", "w", encoding="utf-8", errors="replace")
    p("1/5 Démarrage de l'API...")
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--app-dir", "backend",
                               "--host", "127.0.0.1", "--port", "8000"], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    report = {"status": "started"}
    try:
        for _ in range(60):
            try:
                if httpx.get(API + "/api/health", timeout=2).status_code == 200:
                    break
            except Exception:
                pass
            if server.poll() is not None:
                raise RuntimeError("L'API s'est arrêtée au démarrage, voir logs\\uvicorn_phase3_test.log")
            time.sleep(1)
        report["health"] = httpx.get(API + "/api/health").json()
        p(f"   API prête : {report['health']}")

        p("2/5 Modèles détectés :")
        m = httpx.get(API + "/api/models", timeout=60).json()
        for x in m["models"]:
            p(f"   - {x['name']} : {x['status']} ({x['license']})")
        report["capabilities"] = m["capabilities"]
        if not (m["capabilities"]["modes"]["standard"] and m["capabilities"]["modes"]["dialogue"]):
            raise RuntimeError(f"Options indisponibles : {m['capabilities']['reasons']}")

        p("3/5 Estimation puis envoi de la génération...")
        est = httpx.post(API + "/api/estimate", json=JOB).json()
        p(f"   Estimation : {est['duration_s']} s de vidéo, environ {est['seconds']} s de calcul ({est['note']})")
        r = httpx.post(API + "/api/generations", json=JOB, timeout=30)
        if r.status_code != 201:
            raise RuntimeError(f"Refus de l'API ({r.status_code}) : {r.text}")
        job = r.json()
        report["estimate"] = est
        p(f"   Tâche {job['id']} créée")

        p("4/5 Suivi en direct (WebSocket) :")
        t0 = time.time()
        final = asyncio.run(follow(job["id"]))
        report["wall_s"] = round(time.time() - t0, 1)
        report["job"] = final
        if final["status"] != "succeeded":
            raise RuntimeError(f"Génération {final['status']} : {final.get('error')}")

        p("5/5 Téléchargement et vérification de la vidéo par l'API...")
        v = httpx.get(API + final["result"]["video_url"], timeout=120)
        srt = httpx.get(API + final["result"]["subtitles_url"], timeout=30)
        report["download_bytes"], report["srt"] = len(v.content), srt.text
        res = final["result"]
        p(f"\nOK : {res['video_path']}")
        p(f"   {res['media']['width']}x{res['media']['height']}, {res['media']['duration_s']} s, rendu en {res['elapsed_s']} s")
        p(f"   VRAM max : {res['gpu'].get('vram_used_mib', {}) and res['gpu']['vram_used_mib']['max']} Mio")
        report["status"] = "success"
        return 0
    except Exception as e:
        report["status"], report["error"] = "error", str(e)
        p(f"\nECHEC : {e}")
        return 1
    finally:
        server.terminate()
        try:
            server.wait(60)
        except Exception:
            server.kill()
        log.close()
        out = ROOT / "reports" / "phase3_test_api.json"
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        p(f"Rapport : {out}")
        p("Revenez dans Claude et écrivez : c'est fait")


if __name__ == "__main__":
    sys.exit(main())
