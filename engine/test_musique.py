"""
LOCAL AI VIDEO STUDIO - Phase 5A : première musique avec ACE-Step 1.5 (turbo, tout-en-un) via ComfyUI,
puis premier mixage voix + musique (FFmpeg) sur la vidéo « chat chef et souris » de la Phase 3.

Usage : D:\\AI\\ComfyUI\\.venv\\Scripts\\python.exe engine\\test_musique.py
"""
import json, shutil, subprocess, sys, time, urllib.request, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMFY = Path(r"D:\AI\ComfyUI")
OUTDIR = Path(r"D:\AI\outputs")
BASE = "http://127.0.0.1:8188"
VIDEO = ROOT / "data" / "outputs" / "68dbee9f-10c8-483e-b711-9cb270b678cb" / "video.mp4"

TAGS = ("Whimsical French cafe waltz for an animated film, warm accordion melody, light pizzicato strings, "
        "playful glockenspiel, soft upright bass, cozy Parisian kitchen at night, gentle and humorous, instrumental")
SECONDS = 30.0


def workflow(seed=42):
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "ace_step_1.5_turbo_aio.safetensors"}},
        "2": {"class_type": "TextEncodeAceStepAudio1.5", "inputs": {
            "clip": ["1", 1], "tags": TAGS, "lyrics": "[Instrumental]", "seed": seed, "bpm": 100, "duration": SECONDS,
            "timesignature": "3", "language": "fr", "keyscale": "F major", "generate_audio_codes": True,
            "cfg_scale": 2.0, "temperature": 0.85, "top_p": 0.9, "top_k": 0, "min_p": 0.0}},
        "3": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["2", 0]}},
        "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
        "5": {"class_type": "EmptyAceStep1.5LatentAudio", "inputs": {"seconds": SECONDS, "batch_size": 1}},
        "6": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["2", 0], "negative": ["3", 0],
                                                   "latent_image": ["5", 0], "seed": seed, "steps": 8, "cfg": 1.0,
                                                   "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
        "7": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["6", 0], "vae": ["1", 2]}},
        "8": {"class_type": "SaveAudio", "inputs": {"audio": ["7", 0], "filename_prefix": "tests/musique_ace15"}},
    }


def http(method, path, data=None, timeout=30):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(data).encode() if data else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def ffprobe(p):
    return json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)],
                                     capture_output=True, text=True).stdout or "{}")


def main():
    reports = ROOT / "reports"
    log = open(reports / "phase5A_comfyui.log", "w", encoding="utf-8", errors="replace")
    rep = {"status": "started", "tags": TAGS, "seconds": SECONDS}
    try:
        http("GET", "/system_stats", timeout=3)
        print("ECHEC : un ComfyUI tourne déjà (sans doute lancé par le studio). Arrêtez le studio avec Ctrl+C "
              "dans sa fenêtre PowerShell, puis relancez ce script.", flush=True)
        return
    except Exception:
        pass
    print("1/4 Démarrage de ComfyUI...", flush=True)
    proc = subprocess.Popen([sys.executable, "main.py", "--listen", "127.0.0.1", "--port", "8188",
                             "--output-directory", str(OUTDIR), "--disable-auto-launch"], cwd=COMFY, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(150):
            try:
                http("GET", "/system_stats", timeout=3); break
            except Exception:
                if proc.poll() is not None: raise RuntimeError("ComfyUI s'est arrêté, voir reports\\phase5A_comfyui.log")
                time.sleep(2)
        print(f"2/4 Génération de {SECONDS:.0f} s de musique (ACE-Step 1.5 turbo)...", flush=True)
        t0 = time.time()
        try:
            pid = http("POST", "/prompt", {"prompt": workflow(), "client_id": uuid.uuid4().hex})["prompt_id"]
        except urllib.error.HTTPError as e:
            raise RuntimeError("Workflow refusé : " + e.read().decode(errors="replace")[:3000])
        while True:
            time.sleep(2)
            h = http("GET", f"/history/{pid}")
            if pid in h and h[pid].get("status", {}).get("status_str") in ("success", "error"):
                break
            if proc.poll() is not None: raise RuntimeError("ComfyUI s'est arrêté pendant la génération")
            if time.time() - t0 > 900: raise TimeoutError("Plus de 15 minutes")
        rep["music_s"] = round(time.time() - t0, 1)
        st = h[pid]["status"]
        if st.get("status_str") != "success":
            rep["messages"] = st.get("messages"); raise RuntimeError("Erreur ComfyUI : " + json.dumps(st.get("messages"))[:3000])
        files = [OUTDIR / f.get("subfolder", "") / f["filename"] for o in h[pid]["outputs"].values() for f in o.get("audio", [])]
        music = files[-1]
        dest = ROOT / "data" / "outputs" / "test_musique_ace15.flac"
        shutil.copy2(music, dest)
        info = ffprobe(dest)
        rep["music"] = {"path": str(dest), "duration_s": float(info["format"]["duration"]),
                        "stream": {k: info["streams"][0].get(k) for k in ("codec_name", "sample_rate", "channels")}}
        print(f"   Musique OK en {rep['music_s']} s : {dest}", flush=True)

        print("3/4 Mixage voix + musique (la musique baisse quand on parle)...", flush=True)
        out = ROOT / "data" / "outputs" / "test_mix_chat_souris.mp4"
        flt = ("[0:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume=1.0,asplit=2[voix][sc];"
               "[1:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.35,afade=t=out:st=7.5:d=1.5[mus];"
               "[mus][sc]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=500[musduck];"
               "[voix][musduck]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[mix]")
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(VIDEO), "-i", str(dest), "-filter_complex", flt,
                            "-map", "0:v", "-map", "[mix]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                            "-ac", "2", "-shortest", str(out)], capture_output=True, text=True)
        if r.returncode != 0: raise RuntimeError("FFmpeg : " + r.stderr[-2000:])
        mi = ffprobe(out)
        rep["mix"] = {"path": str(out), "duration_s": float(mi["format"]["duration"]),
                      "audio": [{k: s.get(k) for k in ("codec_name", "sample_rate", "channels")} for s in mi["streams"] if s["codec_type"] == "audio"]}
        print(f"4/4 Mixage OK : {out}", flush=True)
        rep["status"] = "success"
        print("\nOK", flush=True)
    except Exception as e:
        rep["status"], rep["error"] = "error", str(e)
        print(f"\nECHEC : {e}", flush=True)
    finally:
        proc.terminate()
        try: proc.wait(30)
        except Exception: proc.kill()
        log.close()
        (reports / "phase5A_musique.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
        print("Revenez dans Claude et écrivez : c'est fait")


if __name__ == "__main__":
    main()
