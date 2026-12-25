"""
LOCAL AI VIDEO STUDIO - Phase 5B : bruitages et ambiance synchronisés à une vidéo existante,
générés par LTX-2.5 en mode « vidéo vers audio » (aucun nouveau modèle), puis mixage complet
voix + bruitages + musique sur la vidéo « chat chef et souris ».

La vidéo est encodée et figée (masque à 0) : seul l'audio est généré, en suivant l'image.
Usage : D:\\AI\\ComfyUI\\.venv\\Scripts\\python.exe engine\\test_bruitages.py
"""
import json, shutil, subprocess, sys, time, urllib.error, urllib.request, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMFY = Path(r"D:\AI\ComfyUI")
OUTDIR = Path(r"D:\AI\outputs")
BASE = "http://127.0.0.1:8188"
JOB = ROOT / "data" / "outputs" / "68dbee9f-10c8-483e-b711-9cb270b678cb"
VIDEO, VOICE = JOB / "video.mp4", JOB / "dialogue.wav"
MUSIC = ROOT / "data" / "outputs" / "test_musique_ace15.flac"

PROMPT = ("Sound effects and ambience only, no speech, no voices, no talking, no music. A cozy restaurant kitchen at night: "
          "a big pot of soup gently bubbling and simmering, soft steam hiss, a wooden spoon tapping a copper pot, "
          "faint clinking of dishes in the background, low warm room tone.")
NEGATIVE = "speech, talking, voices, dialogue, singing, music, noise, distortion"
SIGMAS = "1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"


def http(method, path, data=None, timeout=30):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(data).encode() if data else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def ffprobe(p):
    return json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)],
                                     capture_output=True, text=True).stdout or "{}")


def workflow(video_name, frames, fps, seed=7):
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "ltx-2.5-22b-distilled-transformer-nvfp4.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors", "type": "ltxv", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ltx-2.5-video-vae-conv-bf16.safetensors"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": "ltx-2.5-audio-vae-bf16.safetensors"}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": PROMPT}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": NEGATIVE}},
        "7": {"class_type": "LTXVConditioning", "inputs": {"positive": ["5", 0], "negative": ["6", 0], "frame_rate": float(fps)}},
        "50": {"class_type": "LoadVideo", "inputs": {"file": video_name}},
        "51": {"class_type": "GetVideoComponents", "inputs": {"video": ["50", 0]}},
        # Demi-résolution : suffisant pour « voir » l'action, deux fois moins de calcul.
        "8": {"class_type": "EmptyLTXVLatentVideo", "inputs": {"width": 640, "height": 352, "length": frames, "batch_size": 1}},
        "52": {"class_type": "LTXVImgToVideoInplace", "inputs": {"vae": ["3", 0], "image": ["51", 0], "latent": ["8", 0],
                                                                 "strength": 1.0, "bypass": False}},
        "9": {"class_type": "LTXVEmptyLatentAudio", "inputs": {"audio_vae": ["4", 0], "frames_number": frames, "frame_rate": fps, "batch_size": 1}},
        "10": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["52", 0], "audio_latent": ["9", 0]}},
        "11": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "12": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler_ancestral"}},
        "13": {"class_type": "ManualSigmas", "inputs": {"sigmas": SIGMAS}},
        "14": {"class_type": "LTXVDualCFGGuider", "inputs": {"model": ["1", 0], "positive": ["7", 0], "negative": ["7", 1],
                                                             "video_cfg": 1.0, "audio_cfg": 1.0}},
        "15": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["11", 0], "guider": ["14", 0], "sampler": ["12", 0],
                                                                 "sigmas": ["13", 0], "latent_image": ["10", 0]}},
        "16": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["15", 0]}},
        "18": {"class_type": "LTXVAudioVAEDecode", "inputs": {"samples": ["16", 1], "audio_vae": ["4", 0]}},
        "19": {"class_type": "SaveAudio", "inputs": {"audio": ["18", 0], "filename_prefix": "tests/bruitages_ltx"}},
    }


def main():
    reports = ROOT / "reports"
    rep = {"status": "started", "prompt": PROMPT}
    try:
        http("GET", "/system_stats", timeout=3)
        print("ECHEC : un ComfyUI tourne déjà. Lancez scripts\\arreter_studio.ps1 puis relancez ce script.", flush=True)
        return
    except Exception:
        pass
    v = ffprobe(VIDEO)
    vs = [s for s in v["streams"] if s["codec_type"] == "video"][0]
    frames, fps = int(vs["nb_frames"]), 24
    assert frames % 8 == 1, f"{frames} images : attendu frames % 8 == 1"
    name = "lais_sfx_test.mp4"
    shutil.copy2(VIDEO, COMFY / "input" / name)
    log = open(reports / "phase5B_comfyui.log", "w", encoding="utf-8", errors="replace")
    print("1/4 Démarrage de ComfyUI...", flush=True)
    proc = subprocess.Popen([sys.executable, "main.py", "--listen", "127.0.0.1", "--port", "8188",
                             "--output-directory", str(OUTDIR), "--disable-auto-launch"], cwd=COMFY, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(150):
            try:
                http("GET", "/system_stats", timeout=3); break
            except Exception:
                if proc.poll() is not None: raise RuntimeError("ComfyUI s'est arrêté, voir reports\\phase5B_comfyui.log")
                time.sleep(2)
        print(f"2/4 Génération des bruitages pour {frames} images ({frames / fps:.1f} s)...", flush=True)
        t0 = time.time()
        try:
            pid = http("POST", "/prompt", {"prompt": workflow(name, frames, fps), "client_id": uuid.uuid4().hex})["prompt_id"]
        except urllib.error.HTTPError as e:
            raise RuntimeError("Workflow refusé : " + e.read().decode(errors="replace")[:3000])
        while True:
            time.sleep(2)
            h = http("GET", f"/history/{pid}")
            if pid in h and h[pid].get("status", {}).get("status_str") in ("success", "error"):
                break
            if proc.poll() is not None: raise RuntimeError("ComfyUI s'est arrêté pendant la génération")
            if time.time() - t0 > 900: raise TimeoutError("Plus de 15 minutes")
        rep["sfx_s"] = round(time.time() - t0, 1)
        st = h[pid]["status"]
        if st.get("status_str") != "success":
            raise RuntimeError("Erreur ComfyUI : " + json.dumps(st.get("messages"), ensure_ascii=False)[:3000])
        f = [OUTDIR / x.get("subfolder", "") / x["filename"] for o in h[pid]["outputs"].values() for x in o.get("audio", [])][-1]
        sfx = ROOT / "data" / "outputs" / "test_bruitages_ltx.flac"
        shutil.copy2(f, sfx)
        rep["sfx"] = {"path": str(sfx), "duration_s": float(ffprobe(sfx)["format"]["duration"])}
        print(f"   Bruitages OK en {rep['sfx_s']} s", flush=True)

        print("3/4 Mixage complet : voix + bruitages + musique...", flush=True)
        out = ROOT / "data" / "outputs" / "test_mix_complet_chat_souris.mp4"
        flt = ("[1:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume=1.0,asplit=2[voix][sc];"
               "[2:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.6[sfx];"
               "[3:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.3,afade=t=out:st=7.5:d=1.5[mus];"
               "[mus][sc]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=400[musduck];"
               "[voix][sfx][musduck]amix=inputs=3:normalize=0:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[mix]")
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(VIDEO), "-i", str(VOICE), "-i", str(sfx), "-i", str(MUSIC),
                            "-filter_complex", flt, "-map", "0:v", "-map", "[mix]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                            "-ar", "48000", "-ac", "2", "-t", f"{frames / fps:.3f}", str(out)], capture_output=True, text=True)
        if r.returncode != 0: raise RuntimeError("FFmpeg : " + r.stderr[-2000:])
        # piste bruitages seule, pour l'écoute
        solo = ROOT / "data" / "outputs" / "test_bruitages_seuls_chat_souris.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(VIDEO), "-i", str(sfx), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(solo)], check=True)
        rep["mix"] = {"path": str(out), "duration_s": float(ffprobe(out)["format"]["duration"]), "sfx_only": str(solo)}
        print(f"4/4 OK : {out}", flush=True)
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
        (reports / "phase5B_bruitages.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
        print("Revenez dans Claude et écrivez : c'est fait")


if __name__ == "__main__":
    main()
