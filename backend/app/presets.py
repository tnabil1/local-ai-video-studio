"""Modèles vidéo, modes, résolutions, durées et estimations du temps de rendu.

Estimations tirées des mesures réelles (RTX 5090 Laptop) :
  LTX-2.5 rapide   960x544,  121 images :  90 s
  LTX-2.5 standard 1280x704, 121 images : 102 s ; 209 images : 148 s
  Wan 2.2 qualité  1280x720,  81 images : 447 s (premier lancement, chargement compris)
"""
from __future__ import annotations

MIN_DURATION_S = 1.0

VIDEO_MODELS = {
    "ltx25": {
        "label": "LTX-2.5", "fps": 24, "max_duration": 20.0, "frame_step": 8,
        "description": "Rapide, son généré avec l'image, dialogues synchronisés aux lèvres.",
        "license": "LTX-2.x Community License (gratuit sous 10 M$ de CA annuel)",
        "audio_modes": ["natif", "dialogue"],
        "modes": {
            "rapide": {"label": "Rapide", "description": "Une passe, idéal pour essayer un prompt.", "multiple": 32,
                       "sizes": [("768x448", "Aperçu 448p"), ("960x544", "544p"), ("1280x704", "704p (lent en passe unique)")],
                       "default": "960x544", "cost": (35.0, 8.7e-7)},
            "standard": {"label": "Standard", "description": "Deux passes (upscaler latent x2), meilleure netteté. Recommandé.",
                         "multiple": 64,
                         "sizes": [("1024x576", "576p"), ("1280x704", "704p (recommandé)"), ("1920x1088", "1088p (expérimental, très lent)")],
                         "default": "1280x704", "cost": (35.0, 6.1e-7)},
        },
        "bench_max": 1280 * 704 * 209,
    },
    "wan22": {
        "label": "Wan 2.2", "fps": 16, "max_duration": 5.0, "frame_step": 4,
        "description": "Images plus détaillées et réalistes, environ 4 fois plus lent, sans son (voix, musique et bruitages ajoutés au mixage).",
        "license": "Apache 2.0",
        "audio_modes": ["aucun", "dialogue"],
        "modes": {
            "qualite": {"label": "Qualité", "description": "Deux experts 14B, accélérateur 4 étapes.", "multiple": 16,
                        "sizes": [("832x480", "480p (plus rapide)"), ("1280x720", "720p (recommandé)")],
                        "default": "1280x720", "cost": (120.0, 4.4e-6)},
        },
        "bench_max": 1280 * 720 * 81,
    },
}
AUDIO_MODES = {
    "natif": ("Son généré par la vidéo", "Ambiance, bruitages et voix produits par LTX-2.5. Les paroles peuvent être approximatives."),
    "dialogue": ("Dialogue exact (voix TTS)", "Répliques générées par Qwen3-TTS. Avec LTX-2.5, la vidéo est animée à partir de ces voix."),
    "aucun": ("Pas de son de la vidéo", "Seules la musique et l'ambiance choisies ci-dessous seront ajoutées."),
}


def model(video_model: str) -> dict:
    if video_model not in VIDEO_MODELS:
        raise ValueError(f"Modèle vidéo inconnu : {video_model}.")
    return VIDEO_MODELS[video_model]


def mode_info(video_model: str, mode: str) -> dict:
    m = model(video_model)
    if mode not in m["modes"]:
        raise ValueError(f"Le mode « {mode} » n'existe pas pour {m['label']}.")
    return m["modes"][mode]


def fps(video_model: str) -> int:
    return model(video_model)["fps"]


def resolutions(video_model: str, mode: str, aspect: str) -> list[dict]:
    out = []
    for rid, label in mode_info(video_model, mode)["sizes"]:
        w, h = (int(x) for x in rid.split("x"))
        if aspect == "9:16":
            w, h = h, w
        out.append({"id": f"{w}x{h}", "label": label, "width": w, "height": h})
    return out


def default_resolution(video_model: str, mode: str, aspect: str) -> str:
    w, h = (int(x) for x in mode_info(video_model, mode)["default"].split("x"))
    return f"{w}x{h}" if aspect == "16:9" else f"{h}x{w}"


def parse_resolution(video_model: str, mode: str, aspect: str, res_id: str | None) -> tuple[int, int]:
    res_id = res_id or default_resolution(video_model, mode, aspect)
    for r in resolutions(video_model, mode, aspect):
        if r["id"] == res_id:
            return r["width"], r["height"]
    raise ValueError(f"Résolution {res_id} indisponible pour {model(video_model)['label']} en mode {mode} ({aspect}).")


def duration_to_frames(seconds: float, video_model: str = "ltx25") -> int:
    """LTX : frames % 8 == 1 (121 = 5,04 s à 24 i/s). Wan : frames % 4 == 1 (81 = 5,06 s à 16 i/s)."""
    m = model(video_model)
    step = m["frame_step"]
    return max(step * 2 + 1, int(round(seconds * m["fps"] / step)) * step + 1)


def estimate(video_model: str, mode: str, width: int, height: int, frames: int) -> dict:
    base, k = mode_info(video_model, mode)["cost"]
    load = width * height * frames
    bench = model(video_model)["bench_max"]
    risk = "normal" if load <= bench else ("eleve" if load <= 2 * bench else "tres_eleve")
    return {
        "seconds": round(base + k * load), "vram_gb": 23.7 if video_model == "ltx25" else 20.8, "risk": risk,
        "note": {"normal": "Dans la plage déjà mesurée sur cette machine.",
                 "eleve": "Au-delà des mesures : rendu plus long, déchargement mémoire probable.",
                 "tres_eleve": "Bien au-delà des mesures : risque d'échec par manque de mémoire."}[risk],
    }


def catalog() -> dict:
    return {
        "duration_min": MIN_DURATION_S,
        "aspects": ["16:9", "9:16"],
        "audio_modes": [{"id": k, "label": v[0], "description": v[1]} for k, v in AUDIO_MODES.items()],
        "models": [
            {"id": mid, "label": m["label"], "description": m["description"], "license": m["license"], "fps": m["fps"],
             "max_duration": m["max_duration"], "audio_modes": m["audio_modes"],
             "modes": [{"id": k, "label": v["label"], "description": v["description"],
                        "resolutions": {a: resolutions(mid, k, a) for a in ("16:9", "9:16")},
                        "default_resolution": {a: default_resolution(mid, k, a) for a in ("16:9", "9:16")}}
                       for k, v in m["modes"].items()]}
            for mid, m in VIDEO_MODELS.items()
        ],
    }
