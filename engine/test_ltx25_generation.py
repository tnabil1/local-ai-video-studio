"""
LOCAL AI VIDEO STUDIO - Phase 2C : première génération réelle LTX-2.5 (texte vers vidéo + audio).

Lance ComfyUI en arrière-plan (sans interface), envoie un workflow LTX-2.5 en format API,
suit la progression, mesure le temps, la VRAM, la température et la puissance GPU,
puis vérifie le MP4 produit avec ffprobe. Écrit un rapport JSON dans reports/.

Usage :
    D:\\AI\\ComfyUI\\.venv\\Scripts\\python.exe engine\\test_ltx25_generation.py [--width 960 --height 544 --frames 121]
"""
import argparse, json, os, shutil, subprocess, sys, threading, time, urllib.error, urllib.request, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMFY = Path(r"D:\AI\ComfyUI")
OUTDIR = Path(r"D:\AI\outputs")
HOST = "127.0.0.1"
PORT = 8188
BASE = f"http://{HOST}:{PORT}"

PROMPT = (
    "Stylized cinematic 3D animated film. Inside an old wooden desk drawer that glows with magical "
    "golden dust, a small yellow pencil with big round expressive eyes and tiny arms argues with a "
    "chubby pink eraser with a grumpy face. Warm volumetric light, shallow depth of field, slow push-in "
    "camera. The pencil jumps and points angrily at the eraser and shouts in French: "
    "\"C'est moi qui écris l'histoire !\" The eraser crosses its arms, rolls its eyes and answers in French "
    "with a deep voice: \"Et moi, je l'efface !\" Exaggerated cartoon expressions, squash and stretch "
    "motion, soft creaking wood sounds and a light magical sparkle ambience."
)
NEGATIVE = "pc game, console game, video game, ugly, blurry, low quality, distorted, watermark, text"
SIGMAS_STAGE1 = "1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"
SIGMAS_STAGE2 = "0.85, 0.7250, 0.4219, 0.0"
# Astuce n°3 contre le « faux langage » en fin de plan.
END_OF_SHOT = (" After the eraser's line, both characters stay completely silent and only stare at each other; "
               "no more speech, only the soft magical sparkle ambience until the end of the shot.")
UPSCALER = "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors"


def duration_to_frames(seconds, fps):
    """Convertit une durée en nombre d'images valide pour LTX (frames % 8 == 1)."""
    return max(9, int(round(seconds * fps / 8.0)) * 8 + 1)


def build_workflow(w, h, frames, fps, seed, mode="rapide", prompt=PROMPT, audio_file=None):
    """mode 'rapide' : une passe à (w, h). mode 'standard' : passe 1 à (w/2, h/2), upscaler x2, passe 2."""
    two_pass = mode == "standard"
    lw, lh = (w // 2, h // 2) if two_pass else (w, h)
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {
            "unet_name": "ltx-2.5-22b-distilled-transformer-nvfp4.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {
            "clip_name": "gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors", "type": "ltxv", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ltx-2.5-video-vae-conv-bf16.safetensors"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": "ltx-2.5-audio-vae-bf16.safetensors"}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": NEGATIVE}},
        "7": {"class_type": "LTXVConditioning", "inputs": {"positive": ["5", 0], "negative": ["6", 0], "frame_rate": float(fps)}},
        "8": {"class_type": "EmptyLTXVLatentVideo", "inputs": {"width": lw, "height": lh, "length": frames, "batch_size": 1}},
        "9": {"class_type": "LTXVEmptyLatentAudio", "inputs": {"audio_vae": ["4", 0], "frames_number": frames, "frame_rate": fps, "batch_size": 1}},
        "10": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["8", 0], "audio_latent": ["9", 0]}},
        "11": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "12": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler_ancestral"}},
        "13": {"class_type": "ManualSigmas", "inputs": {"sigmas": SIGMAS_STAGE1}},
        "14": {"class_type": "LTXVDualCFGGuider", "inputs": {
            "model": ["1", 0], "positive": ["7", 0], "negative": ["7", 1], "video_cfg": 1.0, "audio_cfg": 1.0}},
        "15": {"class_type": "SamplerCustomAdvanced", "inputs": {
            "noise": ["11", 0], "guider": ["14", 0], "sampler": ["12", 0], "sigmas": ["13", 0], "latent_image": ["10", 0]}},
        "16": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["15", 0]}},
    }
    if audio_file:
        # Audio imposé (ex. dialogue TTS) : encodé puis protégé par un masque à 0, il n'est pas
        # régénéré ; le modèle anime l'image en fonction de cet audio (synchronisation des lèvres).
        del wf["9"]
        wf.update({
            "40": {"class_type": "LoadAudio", "inputs": {"audio": audio_file}},
            "41": {"class_type": "TrimAudioDuration", "inputs": {"audio": ["40", 0], "start_index": 0.0,
                                                                 "duration": round(frames / fps, 3)}},
            "42": {"class_type": "LTXVAudioVAEEncode", "inputs": {"audio": ["41", 0], "audio_vae": ["4", 0]}},
            "43": {"class_type": "SolidMask", "inputs": {"value": 0.0, "width": lw, "height": lh}},
            "44": {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["42", 0], "mask": ["43", 0]}},
        })
        wf["10"]["inputs"]["audio_latent"] = ["44", 0]
    final = "16"
    if two_pass:
        wf.update({
            "30": {"class_type": "LatentUpscaleModelLoader", "inputs": {"model_name": UPSCALER}},
            "31": {"class_type": "LTXVLatentUpsampler", "inputs": {"samples": ["16", 0], "upscale_model": ["30", 0], "vae": ["3", 0]}},
            "32": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["31", 0], "audio_latent": ["16", 1]}},
            "33": {"class_type": "RandomNoise", "inputs": {"noise_seed": 42}},
            "34": {"class_type": "ManualSigmas", "inputs": {"sigmas": SIGMAS_STAGE2}},
            "35": {"class_type": "SamplerCustomAdvanced", "inputs": {
                "noise": ["33", 0], "guider": ["14", 0], "sampler": ["12", 0], "sigmas": ["34", 0], "latent_image": ["32", 0]}},
            "36": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["35", 0]}},
        })
        final = "36"
    wf.update({
        "17": {"class_type": "VAEDecodeTiled", "inputs": {
            "samples": [final, 0], "vae": ["3", 0], "tile_size": 512, "overlap": 64, "temporal_size": 64, "temporal_overlap": 16}},
        "18": {"class_type": "LTXVAudioVAEDecode", "inputs": {"samples": [final, 1], "audio_vae": ["4", 0]}},
        "19": {"class_type": "CreateVideo", "inputs": {"images": ["17", 0], "audio": ["18", 0], "fps": float(fps)}},
        "20": {"class_type": "SaveVideo", "inputs": {"video": ["19", 0], "filename_prefix": f"tests/ltx25_{mode}" + ("_audio" if audio_file else ""),
                                                       "format": "mp4", "format.codec": "auto"}},
    })
    if audio_file:
        if two_pass:
            wf["32"]["inputs"]["audio_latent"] = ["44", 0]   # audio protégé aussi en passe 2
        wf["19"]["inputs"]["audio"] = ["41", 0]              # le MP4 garde l'audio TTS original, sans perte
        del wf["18"]
    return wf


class GpuMonitor(threading.Thread):
    """Échantillonne nvidia-smi chaque seconde (VRAM, température, puissance, charge)."""
    def __init__(self):
        super().__init__(daemon=True)
        self.samples, self.stop_flag = [], False
        self.exe = shutil.which("nvidia-smi") or r"C:\Windows\System32\nvidia-smi.exe"

    def run(self):
        q = "memory.used,temperature.gpu,power.draw,utilization.gpu,clocks.sm"
        while not self.stop_flag:
            try:
                out = subprocess.run([self.exe, f"--query-gpu={q}", "--format=csv,noheader,nounits"],
                                     capture_output=True, text=True, timeout=5).stdout.strip()
                vals = [v.strip() for v in out.split(",")]
                self.samples.append([time.time()] + [float(v) if v.replace(".", "", 1).isdigit() else None for v in vals])
            except Exception:
                pass
            time.sleep(1)

    def summary(self):
        def col(i):
            v = [s[i] for s in self.samples if s[i] is not None]
            return (max(v) if v else None, round(sum(v) / len(v), 1) if v else None)
        return {"vram_used_mib_max_avg": col(1), "temp_c_max_avg": col(2), "power_w_max_avg": col(3),
                "gpu_util_pct_max_avg": col(4), "sm_clock_mhz_max_avg": col(5), "n_samples": len(self.samples)}


def http(method, path, data=None, timeout=30):
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def wait_server(proc, timeout=300):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            raise RuntimeError(f"ComfyUI s'est arrêté au démarrage (code {proc.returncode}). Voir le journal.")
        try:
            http("GET", "/system_stats", timeout=3)
            return
        except Exception:
            time.sleep(2)
    raise TimeoutError("ComfyUI n'a pas répondu en 5 minutes.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--width", type=int, default=960)
    ap.add_argument("--height", type=int, default=544)
    ap.add_argument("--frames", type=int, default=121)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--mode", choices=["rapide", "standard"], default="rapide")
    ap.add_argument("--duration", type=float, default=None, help="durée en secondes (remplace --frames)")
    ap.add_argument("--end-silence", action="store_true", help="ajoute au prompt la consigne de fin de plan silencieuse")
    ap.add_argument("--prompt-file", default=None, help="fichier texte UTF-8 contenant le prompt (remplace le prompt par défaut)")
    ap.add_argument("--audio", default=None, help="fichier audio (dans D:\\AI\\ComfyUI\\input) qui pilote la vidéo")
    a = ap.parse_args()
    if a.duration:
        a.frames = duration_to_frames(a.duration, a.fps)
    mult = 64 if a.mode == "standard" else 32
    assert a.width % mult == 0 and a.height % mult == 0, f"largeur et hauteur : multiples de {mult} en mode {a.mode}"
    assert a.frames % 8 == 1, "nombre d'images : frames % 8 == 1 (ex. 121)"
    base_prompt = Path(a.prompt_file).read_text(encoding="utf-8").strip() if a.prompt_file else PROMPT
    prompt = base_prompt + (END_OF_SHOT if a.end_silence else "")

    tag = time.strftime("%Y%m%d_%H%M%S")
    reports = ROOT / "reports"; reports.mkdir(exist_ok=True)
    comfy_log = open(reports / f"phase2C_comfyui_{tag}.log", "w", encoding="utf-8", errors="replace")
    report = {"tag": tag, "params": vars(a), "prompt": prompt, "status": "started"}

    print("1/4 Démarrage de ComfyUI en arrière-plan...", flush=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.Popen([sys.executable, "main.py", "--listen", HOST, "--port", str(PORT),
                             "--output-directory", str(OUTDIR), "--disable-auto-launch"],
                            cwd=COMFY, stdout=comfy_log, stderr=subprocess.STDOUT, env=env)
    mon = GpuMonitor()
    try:
        wait_server(proc)
        report["system_stats"] = http("GET", "/system_stats")
        print(f"2/4 Envoi du workflow LTX-2.5, mode {a.mode} "
              f"({a.width}x{a.height}, {a.frames} images = {a.frames / a.fps:.1f} s)...", flush=True)
        mon.start()
        t0 = time.time()
        try:
            resp = http("POST", "/prompt", {"prompt": build_workflow(a.width, a.height, a.frames, a.fps, a.seed, a.mode, prompt, a.audio),
                                            "client_id": str(uuid.uuid4())})
        except urllib.error.HTTPError as e:
            report["status"] = "rejected"
            report["error"] = e.read().decode(errors="replace")
            raise RuntimeError("Workflow refusé par ComfyUI : " + report["error"][:2000])
        pid = resp["prompt_id"]
        print("3/4 Génération en cours (le premier lancement charge ~36 Go de modèles, patience)...", flush=True)
        last = 0
        while True:
            time.sleep(3)
            if proc.poll() is not None:
                raise RuntimeError(f"ComfyUI s'est arrêté pendant la génération (code {proc.returncode}).")
            h = http("GET", f"/history/{pid}")
            if pid in h:
                entry = h[pid]
                st = entry.get("status", {})
                if st.get("completed") or st.get("status_str") in ("success", "error"):
                    break
            el = int(time.time() - t0)
            if el - last >= 30:
                last = el
                v = mon.samples[-1][1] if mon.samples else "?"
                print(f"   ... {el} s écoulées, VRAM utilisée : {v} Mio", flush=True)
        elapsed = round(time.time() - t0, 1)
        mon.stop_flag = True
        report["elapsed_s"] = elapsed
        report["gpu"] = mon.summary()
        report["comfy_status"] = st
        if st.get("status_str") != "success":
            report["status"] = "error"
            report["messages"] = st.get("messages")
            raise RuntimeError("Erreur pendant l'exécution, voir le rapport et le journal ComfyUI.")

        print("4/4 Vérification du fichier produit...", flush=True)
        files = []
        for out in entry.get("outputs", {}).values():
            for key in ("videos", "images", "gifs"):
                for f in out.get(key, []):
                    files.append(OUTDIR / f.get("subfolder", "") / f["filename"])
        if not files:
            files = sorted(OUTDIR.joinpath("tests").glob(f"ltx25_{a.mode}" + ("_audio" if a.audio else "") + "*"), key=os.path.getmtime)[-1:]
        mp4 = files[-1]
        probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)],
                                          capture_output=True, text=True).stdout or "{}")
        streams = probe.get("streams", [])
        report["output"] = {
            "path": str(mp4), "size_mb": round(mp4.stat().st_size / 1e6, 2),
            "duration_s": float(probe.get("format", {}).get("duration", 0)),
            "video": [f'{s.get("codec_name")} {s.get("width")}x{s.get("height")} {s.get("r_frame_rate")}' for s in streams if s.get("codec_type") == "video"],
            "audio": [f'{s.get("codec_name")} {s.get("sample_rate")} Hz {s.get("channels")} ch' for s in streams if s.get("codec_type") == "audio"],
        }
        ok = mp4.stat().st_size > 0 and report["output"]["video"] and report["output"]["audio"]
        report["status"] = "success" if ok else "incomplete_output"
        dest = ROOT / "data" / "outputs" / mp4.name
        shutil.copy2(mp4, dest)
        report["output"]["copy_in_project"] = str(dest)
        print(f"\nOK : {mp4}\n   durée de rendu : {elapsed} s | VRAM max : {report['gpu']['vram_used_mib_max_avg'][0]} Mio", flush=True)
    except Exception as e:
        report.setdefault("error", repr(e))
        if report["status"] == "started":
            report["status"] = "error"
        print(f"\nECHEC : {e}", flush=True)
    finally:
        mon.stop_flag = True
        try:
            proc.terminate(); proc.wait(timeout=30)
        except Exception:
            proc.kill()
        comfy_log.close()
        path = reports / f"phase2C_resultat_{tag}.json"
        path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Rapport : {path}")
        print("Revenez dans Claude et écrivez : c'est fait")


if __name__ == "__main__":
    main()
