"""Phase 5C : bruitages avec Stable Audio 3 Small SFX, puis mixage complet voix + bruitages + musique."""
import json, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from comfy_run import Comfy, ffprobe  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
JOB = ROOT / "data" / "outputs" / "68dbee9f-10c8-483e-b711-9cb270b678cb"
OUT = ROOT / "data" / "outputs"
SFX = [
    ("ambiance", "Cozy restaurant kitchen ambience at night, a large pot of soup gently bubbling and simmering on a gas stove, "
                 "soft steam hiss, faint clinking of plates in the background, warm small indoor room. Length: 10 seconds", 10.0),
    ("cuillere", "Wooden spoon tapping twice on the rim of a copper pot, close perspective, short resonant metallic knocks. "
                 "Length: 2 seconds", 2.0),
]


def wf(prompt, seconds, prefix, seed=11):
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "stable_audio_3_small_sfx.safetensors"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "t5gemma_b_b_ul2.safetensors", "type": "stable_audio", "device": "default"}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": ""}},
        "5": {"class_type": "EmptyLatentAudio", "inputs": {"seconds": seconds, "batch_size": 1}},
        "6": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["3", 0], "negative": ["4", 0], "latent_image": ["5", 0],
                                                   "seed": seed, "steps": 8, "cfg": 1.0, "sampler_name": "lcm", "scheduler": "simple", "denoise": 1.0}},
        "7": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["6", 0], "vae": ["1", 2]}},
        "8": {"class_type": "SaveAudio", "inputs": {"audio": ["7", 0], "filename_prefix": prefix}},
    }


def main():
    rep = {"status": "started", "sfx": {}}
    try:
        with Comfy(ROOT / "reports" / "phase5C_sfx_comfyui.log") as c:
            for name, prompt, sec in SFX:
                print(f"Bruitage « {name} » ({sec:.0f} s)...", flush=True)
                files, t, gpu = c.run(wf(prompt, sec, f"tests/sa3_{name}"))
                dest = OUT / f"test_sa3_{name}.flac"
                shutil.copy2(files[-1], dest)
                rep["sfx"][name] = {"path": str(dest), "seconds": t, "duration_s": float(ffprobe(dest)["format"]["duration"]), "gpu": gpu}
                print(f"   OK en {t} s", flush=True)
        print("Mixage : voix + ambiance + cuillère (à 1,0 s) + musique...", flush=True)
        out = OUT / "test_mix_complet_v2_chat_souris.mp4"
        flt = ("[1:a]aresample=48000,pan=stereo|c0=c0|c1=c0,asplit=2[voix][sc];"
               "[2:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.5[amb];"
               "[3:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.8,adelay=1000|1000[cuil];"
               "[4:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.3,afade=t=out:st=7.5:d=1.5[mus];"
               "[mus][sc]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=250[musd];"
               "[voix][amb][cuil][musd]amix=inputs=4:normalize=0:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[mix]")
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(JOB / "video.mp4"), "-i", str(JOB / "dialogue.wav"),
                            "-i", rep["sfx"]["ambiance"]["path"], "-i", rep["sfx"]["cuillere"]["path"],
                            "-i", str(OUT / "test_musique_ace15.flac"), "-filter_complex", flt, "-map", "0:v", "-map", "[mix]",
                            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-t", "9.042", str(out)],
                           capture_output=True, text=True)
        if r.returncode != 0: raise RuntimeError("FFmpeg : " + r.stderr[-2000:])
        rep["mix"] = str(out); rep["status"] = "success"
        print(f"OK : {out}", flush=True)
    except Exception as e:
        rep["status"], rep["error"] = "error", str(e); print(f"ECHEC : {e}", flush=True)
    (ROOT / "reports" / "phase5C_sfx.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0 if rep["status"] == "success" else 1


if __name__ == "__main__":
    sys.exit(main())
