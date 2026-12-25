"""Workflows ComfyUI pour la musique (ACE-Step 1.5 turbo) et les bruitages (Stable Audio 3 Small SFX), validés en Phase 5."""
from __future__ import annotations

ACE_CKPT = "ace_step_1.5_turbo_aio.safetensors"
SA3_CKPT = "stable_audio_3_small_sfx.safetensors"
SA3_TEXT = "t5gemma_b_b_ul2.safetensors"


def music(*, prompt: str, seconds: float, seed: int, filename_prefix: str) -> dict:
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ACE_CKPT}},
        "2": {"class_type": "TextEncodeAceStepAudio1.5", "inputs": {
            "clip": ["1", 1], "tags": prompt + ", instrumental", "lyrics": "[Instrumental]", "seed": seed, "bpm": 100,
            "duration": float(seconds), "timesignature": "4", "language": "en", "keyscale": "C major",
            "generate_audio_codes": True, "cfg_scale": 2.0, "temperature": 0.85, "top_p": 0.9, "top_k": 0, "min_p": 0.0}},
        "3": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["2", 0]}},
        "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
        "5": {"class_type": "EmptyAceStep1.5LatentAudio", "inputs": {"seconds": float(seconds), "batch_size": 1}},
        "6": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["5", 0],
                                                   "seed": seed, "steps": 8, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple",
                                                   "denoise": 1.0}},
        "7": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["6", 0], "vae": ["1", 2]}},
        "8": {"class_type": "SaveAudio", "inputs": {"audio": ["7", 0], "filename_prefix": filename_prefix}},
    }


def ambience(*, prompt: str, seconds: float, seed: int, filename_prefix: str) -> dict:
    text = prompt.rstrip(". ") + f". Length: {max(1, round(seconds))} seconds"
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": SA3_CKPT}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": SA3_TEXT, "type": "stable_audio", "device": "default"}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": text}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": ""}},
        "5": {"class_type": "EmptyLatentAudio", "inputs": {"seconds": float(seconds), "batch_size": 1}},
        "6": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["3", 0], "negative": ["4", 0], "latent_image": ["5", 0],
                                                   "seed": seed, "steps": 8, "cfg": 1.0, "sampler_name": "lcm", "scheduler": "simple",
                                                   "denoise": 1.0}},
        "7": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["6", 0], "vae": ["1", 2]}},
        "8": {"class_type": "SaveAudio", "inputs": {"audio": ["7", 0], "filename_prefix": filename_prefix}},
    }
