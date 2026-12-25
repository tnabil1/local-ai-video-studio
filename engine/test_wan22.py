"""Phase 5D : premier test de Wan 2.2 14B texte vers vidéo (FP8 + accélérateur 4 étapes lightx2v), 1280x720, 5 s à 16 i/s."""
import json, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from comfy_run import Comfy, ffprobe  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROMPT = ("Cinematic stylized 3D animated film. A tiny brave hedgehog wearing a red scarf walks along a mossy log in an "
          "enchanted forest at golden hour, fireflies drifting, soft volumetric light through tall trees, the hedgehog "
          "stops, sniffs a glowing mushroom and smiles. Slow tracking camera from the side, shallow depth of field.")
NEGATIVE = ("色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，"
            "多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走")


def wf(w, h, seconds, fps=16, seed=1234):
    frames = int(seconds * fps) + 1  # Wan : frames % 4 == 1 (81 = 5 s)
    return frames, {
        "1": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}},
        "2": {"class_type": "VAELoader", "inputs": {"vae_name": "wan_2.1_vae.safetensors"}},
        "3": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors", "weight_dtype": "default"}},
        "4": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors", "weight_dtype": "default"}},
        "5": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["3", 0], "lora_name": "wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors", "strength_model": 1.0}},
        "6": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["4", 0], "lora_name": "wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors", "strength_model": 1.0}},
        "7": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["5", 0], "shift": 5.0}},
        "8": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["6", 0], "shift": 5.0}},
        "9": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 0], "text": PROMPT}},
        "10": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 0], "text": NEGATIVE}},
        "11": {"class_type": "EmptyHunyuanLatentVideo", "inputs": {"width": w, "height": h, "length": frames, "batch_size": 1}},
        "12": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["7", 0], "add_noise": "enable", "noise_seed": seed, "steps": 4, "cfg": 1.0,
                                                            "sampler_name": "euler", "scheduler": "simple", "positive": ["9", 0], "negative": ["10", 0],
                                                            "latent_image": ["11", 0], "start_at_step": 0, "end_at_step": 2,
                                                            "return_with_leftover_noise": "enable"}},
        "13": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["8", 0], "add_noise": "disable", "noise_seed": 0, "steps": 4, "cfg": 1.0,
                                                            "sampler_name": "euler", "scheduler": "simple", "positive": ["9", 0], "negative": ["10", 0],
                                                            "latent_image": ["12", 0], "start_at_step": 2, "end_at_step": 4,
                                                            "return_with_leftover_noise": "disable"}},
        "14": {"class_type": "VAEDecode", "inputs": {"samples": ["13", 0], "vae": ["2", 0]}},
        "15": {"class_type": "CreateVideo", "inputs": {"images": ["14", 0], "fps": float(fps)}},
        "16": {"class_type": "SaveVideo", "inputs": {"video": ["15", 0], "filename_prefix": "tests/wan22_t2v", "format": "mp4", "format.codec": "auto"}},
    }


def main():
    rep = {"status": "started", "prompt": PROMPT, "runs": []}
    try:
        with Comfy(ROOT / "reports" / "phase5D_wan_comfyui.log") as c:
            for w, h in ((1280, 720),):
                frames, workflow = wf(w, h, 5)
                print(f"Wan 2.2 : {w}x{h}, {frames} images à 16 i/s (5 s). Le premier passage charge ~35 Go de modèles...", flush=True)
                files, t, gpu = c.run(workflow, timeout=3600)
                dest = ROOT / "data" / "outputs" / f"test_wan22_{w}x{h}.mp4"
                shutil.copy2(files[-1], dest)
                info = ffprobe(dest)
                v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
                rep["runs"].append({"size": f"{w}x{h}", "frames": frames, "seconds": t, "gpu": gpu, "path": str(dest),
                                    "probe": {"w": v["width"], "h": v["height"], "fps": v["r_frame_rate"], "duration_s": float(info["format"]["duration"])}})
                print(f"   OK en {t} s, VRAM max {gpu.get('vram_mib', {}).get('max')} Mio : {dest}", flush=True)
        rep["status"] = "success"
    except Exception as e:
        rep["status"], rep["error"] = "error", str(e); print(f"ECHEC : {e}", flush=True)
    (ROOT / "reports" / "phase5D_wan22.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0 if rep["status"] == "success" else 1


if __name__ == "__main__":
    sys.exit(main())
