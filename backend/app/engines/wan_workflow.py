"""Workflow ComfyUI (format API) pour Wan 2.2 14B texte vers vidéo, validé en Phase 5 (reports/phase5_analyse.md).

Deux experts FP8 (bruit fort puis bruit faible) + LoRA lightx2v 4 étapes, CFG 1, 16 i/s, sans son.
"""
from __future__ import annotations

NEGATIVE_DEFAULT = ("色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，"
                    "残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，杂乱的背景，"
                    "三条腿，背景人很多，倒着走")
FILES = {
    "clip": "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
    "vae": "wan_2.1_vae.safetensors",
    "high": "wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors",
    "low": "wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors",
    "lora_high": "wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors",
    "lora_low": "wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors",
}


def build(*, prompt: str, width: int, height: int, frames: int, fps: int, seed: int, filename_prefix: str,
          negative: str | None = None) -> dict:
    if width % 16 or height % 16:
        raise ValueError("Wan 2.2 : largeur et hauteur doivent être des multiples de 16.")
    if frames % 4 != 1:
        raise ValueError("Wan 2.2 : le nombre d'images doit vérifier frames % 4 == 1.")
    ks = {"steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "positive": ["9", 0], "negative": ["10", 0]}
    return {
        "1": {"class_type": "CLIPLoader", "inputs": {"clip_name": FILES["clip"], "type": "wan", "device": "default"}},
        "2": {"class_type": "VAELoader", "inputs": {"vae_name": FILES["vae"]}},
        "3": {"class_type": "UNETLoader", "inputs": {"unet_name": FILES["high"], "weight_dtype": "default"}},
        "4": {"class_type": "UNETLoader", "inputs": {"unet_name": FILES["low"], "weight_dtype": "default"}},
        "5": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["3", 0], "lora_name": FILES["lora_high"], "strength_model": 1.0}},
        "6": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["4", 0], "lora_name": FILES["lora_low"], "strength_model": 1.0}},
        "7": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["5", 0], "shift": 5.0}},
        "8": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["6", 0], "shift": 5.0}},
        "9": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 0], "text": prompt}},
        "10": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 0], "text": negative or NEGATIVE_DEFAULT}},
        "11": {"class_type": "EmptyHunyuanLatentVideo", "inputs": {"width": width, "height": height, "length": frames, "batch_size": 1}},
        "12": {"class_type": "KSamplerAdvanced", "inputs": {**ks, "model": ["7", 0], "add_noise": "enable", "noise_seed": seed,
                                                            "latent_image": ["11", 0], "start_at_step": 0, "end_at_step": 2,
                                                            "return_with_leftover_noise": "enable"}},
        "13": {"class_type": "KSamplerAdvanced", "inputs": {**ks, "model": ["8", 0], "add_noise": "disable", "noise_seed": 0,
                                                            "latent_image": ["12", 0], "start_at_step": 2, "end_at_step": 4,
                                                            "return_with_leftover_noise": "disable"}},
        "14": {"class_type": "VAEDecode", "inputs": {"samples": ["13", 0], "vae": ["2", 0]}},
        "15": {"class_type": "CreateVideo", "inputs": {"images": ["14", 0], "fps": float(fps)}},
        "16": {"class_type": "SaveVideo", "inputs": {"video": ["15", 0], "filename_prefix": filename_prefix,
                                                     "format": "mp4", "format.codec": "auto"}},
    }
