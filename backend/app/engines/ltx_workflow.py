"""Construction des workflows ComfyUI (format API) pour LTX-2.5.

Validés en Phase 2 (reports/phase2_analyse.md) :
- 'rapide'   : une passe, 8 étapes distillées ;
- 'standard' : passe 1 à mi-résolution, upscaler latent x2, passe 2 en 3 étapes ;
- audio_file : dialogue TTS imposé (masque à 0), la vidéo est animée à partir de cet audio.
"""
from __future__ import annotations

NEGATIVE_DEFAULT = "pc game, console game, video game, ugly, blurry, low quality, distorted, watermark, text"
SIGMAS_STAGE1 = "1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"
SIGMAS_STAGE2 = "0.85, 0.7250, 0.4219, 0.0"
END_OF_SHOT = (" After the last line of dialogue, the characters stay completely silent; no more speech, "
               "only the soft ambience until the end of the shot.")
FILES = {
    "unet": "ltx-2.5-22b-distilled-transformer-nvfp4.safetensors",
    "clip": "gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors",
    "vae_video": "ltx-2.5-video-vae-conv-bf16.safetensors",
    "vae_audio": "ltx-2.5-audio-vae-bf16.safetensors",
    "upscaler": "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors",
}


def build(*, prompt: str, width: int, height: int, frames: int, fps: int, seed: int, mode: str,
          filename_prefix: str, negative: str | None = None, audio_file: str | None = None,
          end_silence: bool = False) -> dict:
    two_pass = mode == "standard"
    if two_pass and (width % 64 or height % 64):
        raise ValueError("Mode standard : largeur et hauteur doivent être des multiples de 64.")
    if not two_pass and (width % 32 or height % 32):
        raise ValueError("Largeur et hauteur doivent être des multiples de 32.")
    if frames % 8 != 1:
        raise ValueError("Le nombre d'images doit vérifier frames % 8 == 1.")
    text = prompt + (END_OF_SHOT if end_silence and not audio_file else "")
    lw, lh = (width // 2, height // 2) if two_pass else (width, height)
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": FILES["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": FILES["clip"], "type": "ltxv", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": FILES["vae_video"]}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": FILES["vae_audio"]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": text}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": negative or NEGATIVE_DEFAULT}},
        "7": {"class_type": "LTXVConditioning", "inputs": {"positive": ["5", 0], "negative": ["6", 0], "frame_rate": float(fps)}},
        "8": {"class_type": "EmptyLTXVLatentVideo", "inputs": {"width": lw, "height": lh, "length": frames, "batch_size": 1}},
        "9": {"class_type": "LTXVEmptyLatentAudio", "inputs": {"audio_vae": ["4", 0], "frames_number": frames, "frame_rate": fps, "batch_size": 1}},
        "10": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["8", 0], "audio_latent": ["9", 0]}},
        "11": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "12": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler_ancestral"}},
        "13": {"class_type": "ManualSigmas", "inputs": {"sigmas": SIGMAS_STAGE1}},
        "14": {"class_type": "LTXVDualCFGGuider", "inputs": {"model": ["1", 0], "positive": ["7", 0], "negative": ["7", 1],
                                                             "video_cfg": 1.0, "audio_cfg": 1.0}},
        "15": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["11", 0], "guider": ["14", 0], "sampler": ["12", 0],
                                                                 "sigmas": ["13", 0], "latent_image": ["10", 0]}},
        "16": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["15", 0]}},
    }
    if audio_file:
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
            "30": {"class_type": "LatentUpscaleModelLoader", "inputs": {"model_name": FILES["upscaler"]}},
            "31": {"class_type": "LTXVLatentUpsampler", "inputs": {"samples": ["16", 0], "upscale_model": ["30", 0], "vae": ["3", 0]}},
            "32": {"class_type": "LTXVConcatAVLatent", "inputs": {"video_latent": ["31", 0],
                                                                  "audio_latent": ["44", 0] if audio_file else ["16", 1]}},
            "33": {"class_type": "RandomNoise", "inputs": {"noise_seed": 42}},
            "34": {"class_type": "ManualSigmas", "inputs": {"sigmas": SIGMAS_STAGE2}},
            "35": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["33", 0], "guider": ["14", 0], "sampler": ["12", 0],
                                                                     "sigmas": ["34", 0], "latent_image": ["32", 0]}},
            "36": {"class_type": "LTXVSeparateAVLatent", "inputs": {"av_latent": ["35", 0]}},
        })
        final = "36"
    wf.update({
        "17": {"class_type": "VAEDecodeTiled", "inputs": {"samples": [final, 0], "vae": ["3", 0], "tile_size": 512,
                                                          "overlap": 64, "temporal_size": 64, "temporal_overlap": 16}},
        "19": {"class_type": "CreateVideo", "inputs": {"images": ["17", 0], "fps": float(fps),
                                                       "audio": ["41", 0] if audio_file else ["18", 0]}},
        "20": {"class_type": "SaveVideo", "inputs": {"video": ["19", 0], "filename_prefix": filename_prefix,
                                                     "format": "mp4", "format.codec": "auto"}},
    })
    if not audio_file:
        wf["18"] = {"class_type": "LTXVAudioVAEDecode", "inputs": {"samples": [final, 1], "audio_vae": ["4", 0]}}
    return wf


def check_graph(wf: dict) -> list[str]:
    """Retourne la liste des liens cassés (vide si le graphe est cohérent)."""
    return [f"{nid}.{k} -> {v[0]}" for nid, n in wf.items() for k, v in n["inputs"].items()
            if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str) and v[0] not in wf]
