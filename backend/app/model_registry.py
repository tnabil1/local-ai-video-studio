"""Détection des modèles installés, avec licence, usage et instructions d'installation."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import get_settings


@dataclass(frozen=True)
class ModelSpec:
    id: str
    name: str
    category: str
    folder: str                         # relatif à D:\AI\models
    files: tuple[tuple[str, int], ...]  # (chemin relatif, taille exacte en octets ; 0 = au moins 1 Go)
    license: str
    license_note: str
    used_for: tuple[str, ...]           # fonctionnalités qui en dépendent
    install: str


LTX, WAN = "ltx-2.5", "wan2.2/split_files"
LTX_LIC = ("LTX-2.x Community License", "Usage commercial gratuit sous 10 M$ de CA annuel ; au-delà, licence payante.")
SPECS: tuple[ModelSpec, ...] = (
    ModelSpec("ltx25-transformer", "LTX-2.5 22B distillé (NVFP4)", "video", LTX,
              (("diffusion_models/ltx-2.5-22b-distilled-transformer-nvfp4.safetensors", 18721548408),), *LTX_LIC,
              ("ltx25:rapide", "ltx25:standard"), "scripts\\phase2_etapeB_modeles.ps1"),
    ModelSpec("ltx25-text-encoder", "Gemma 4 12B (encodeur texte LTX, int8)", "video", LTX,
              (("text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors", 15372969374),), *LTX_LIC,
              ("ltx25:rapide", "ltx25:standard"), "scripts\\phase2_etapeB_modeles.ps1"),
    ModelSpec("ltx25-vae", "VAE vidéo et audio LTX-2.5", "video", LTX,
              (("vae/ltx-2.5-video-vae-conv-bf16.safetensors", 1452269922), ("vae/ltx-2.5-audio-vae-bf16.safetensors", 364866540)),
              *LTX_LIC, ("ltx25:rapide", "ltx25:standard"), "scripts\\phase2_etapeB_modeles.ps1"),
    ModelSpec("ltx25-upscaler", "Upscaler latent spatial x2 (LTX-2.5)", "video", LTX,
              (("latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors", 995778752),), *LTX_LIC,
              ("ltx25:standard",), "scripts\\phase2_etapeD_deux_passes.ps1"),
    ModelSpec("wan22-t2v", "Wan 2.2 14B texte vers vidéo (FP8, 2 experts + accélérateur 4 étapes)", "video", WAN,
              (("diffusion_models/wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors", 14293923632),
               ("diffusion_models/wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors", 14293923632),
               ("text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors", 6735906897),
               ("vae/wan_2.1_vae.safetensors", 253815318),
               ("loras/wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors", 1226977424),
               ("loras/wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors", 1226977424)),
              "Apache 2.0", "Usage commercial autorisé.", ("wan22:qualite",), "scripts\\phase5_etapeC_sfx_wan.ps1"),
    ModelSpec("qwen3-tts-voicedesign", "Qwen3-TTS 1.7B VoiceDesign (voix)", "audio", "qwen3-tts-1.7b-voicedesign",
              (("model.safetensors", 3833402552),), "Apache 2.0", "Usage commercial autorisé.", ("dialogue",),
              "scripts\\phase2_etapeE_dialogue_tts.ps1"),
    ModelSpec("ace-step-15", "ACE-Step 1.5 turbo (musique)", "audio", "ace-step",
              (("checkpoints/ace_step_1.5_turbo_aio.safetensors", 10025478736),), "MIT (poids d'origine)",
              "Usage commercial autorisé.", ("music",), "scripts\\phase5_etapeA_musique.ps1"),
    ModelSpec("stable-audio-3-sfx", "Stable Audio 3 Small SFX (bruitages)", "audio", "stable-audio-3",
              (("checkpoints/stable_audio_3_small_sfx.safetensors", 2270384940), ("text_encoders/t5gemma_b_b_ul2.safetensors", 0)),
              "Stability AI Community License", "Gratuit sous 1 M$ de CA annuel ; au-delà, licence Enterprise.", ("ambience",),
              "scripts\\phase5_etapeC_sfx_wan.ps1"),
)
FEATURES = ("ltx25:rapide", "ltx25:standard", "wan22:qualite", "dialogue", "music", "ambience")


def _check(spec: ModelSpec, root: Path) -> dict:
    files, ok, present = [], True, 0
    for rel, size in spec.files:
        p = root / spec.folder / rel
        exists = p.is_file()
        actual = p.stat().st_size if exists else 0
        good = exists and (actual == size if size else actual > 1_000_000_000)
        ok &= good
        present += exists
        files.append({"path": str(p), "expected_bytes": size, "actual_bytes": actual, "ok": good})
    return {"id": spec.id, "name": spec.name, "category": spec.category,
            "status": "installed" if ok else ("partial" if present else "missing"),
            "license": spec.license, "license_note": spec.license_note, "used_for": list(spec.used_for),
            "size_gb": round(sum(s for _, s in spec.files) / 1e9, 2) or None, "install": spec.install, "files": files}


def scan() -> list[dict]:
    root = get_settings().models_dir
    return [_check(s, root) for s in SPECS]


def capabilities(models: list[dict] | None = None) -> dict:
    """Fonctionnalités réellement utilisables : aucune option fictive côté interface."""
    s = get_settings()
    if s.engine == "fake":
        return {"features": {f: True for f in FEATURES}, "reasons": {}, "note": "Moteur de test : aucun modèle réel n'est utilisé."}
    models = models or scan()
    ok = {m["id"] for m in models if m["status"] == "installed"}
    feats, reasons = {}, {}
    for f in FEATURES:
        needed = [m for m in models if f in m["used_for"]]
        missing = [m["name"] for m in needed if m["id"] not in ok]
        if not s.comfy_python.is_file():
            missing.append("ComfyUI (scripts\\phase2_etapeA_comfyui.ps1)")
        if f == "dialogue" and not s.tts_python.is_file():
            missing.append("environnement TTS (scripts\\phase2_etapeE_dialogue_tts.ps1)")
        feats[f] = not missing
        if missing:
            reasons[f] = "Manquant : " + ", ".join(missing)
    return {"features": feats, "reasons": reasons}


def required_features(params: dict) -> list[str]:
    req = [f"{params['video_model']}:{params['mode']}"]
    if params.get("audio_mode") == "dialogue":
        req.append("dialogue")
    if params.get("music"):
        req.append("music")
    if params.get("ambience"):
        req.append("ambience")
    return req
