"""Configuration centrale. Chaque chemin peut être remplacé par une variable d'environnement LAIS_*."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _path(env: str, default: Path) -> Path:
    v = os.environ.get(env)
    return Path(v) if v else default


@dataclass(frozen=True)
class Settings:
    project_root: Path
    data_dir: Path
    outputs_dir: Path
    db_path: Path
    logs_dir: Path
    ai_root: Path
    models_dir: Path
    comfy_dir: Path
    comfy_python: Path
    comfy_output: Path
    comfy_input: Path
    comfy_host: str
    comfy_port: int
    tts_python: Path
    tts_script: Path
    engine: str  # "comfyui" en production, "fake" pour les tests

    @property
    def comfy_url(self) -> str:
        return f"http://{self.comfy_host}:{self.comfy_port}"


@lru_cache
def get_settings() -> Settings:
    data = _path("LAIS_DATA_DIR", PROJECT_ROOT / "data")
    ai = _path("LAIS_AI_ROOT", Path(r"D:\AI"))
    comfy = ai / "ComfyUI"
    return Settings(
        project_root=PROJECT_ROOT,
        data_dir=data,
        outputs_dir=data / "outputs",
        db_path=_path("LAIS_DB_PATH", data / "studio.db"),
        logs_dir=_path("LAIS_LOGS_DIR", PROJECT_ROOT / "logs"),
        ai_root=ai,
        models_dir=ai / "models",
        comfy_dir=comfy,
        comfy_python=comfy / ".venv" / "Scripts" / "python.exe",
        comfy_output=ai / "outputs",
        comfy_input=comfy / "input",
        comfy_host=os.environ.get("LAIS_COMFY_HOST", "127.0.0.1"),
        comfy_port=int(os.environ.get("LAIS_COMFY_PORT", "8188")),
        tts_python=ai / "tts" / ".venv" / "Scripts" / "python.exe",
        tts_script=PROJECT_ROOT / "engine" / "tts_dialogue.py",
        engine=os.environ.get("LAIS_ENGINE", "comfyui"),
    )
