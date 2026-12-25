"""Schémas d'entrée et de sortie de l'API (Pydantic v2)."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from . import presets


class DialogueLine(BaseModel):
    character: str = Field(min_length=1, max_length=40, description="Identifiant du personnage, ex. 'robot'")
    text: str = Field(min_length=1, max_length=400)


class MusicSpec(BaseModel):
    prompt: str = Field(min_length=3, max_length=600, description="Style, instruments, ambiance (anglais conseillé)")
    volume: float = Field(default=0.3, ge=0.0, le=2.0)


class AmbienceSpec(BaseModel):
    prompt: str = Field(min_length=3, max_length=600, description="Lieu et sons d'ambiance (anglais conseillé)")
    volume: float = Field(default=0.5, ge=0.0, le=2.0)


class GenerationCreate(BaseModel):
    video_model: Literal["ltx25", "wan22"] = "ltx25"
    prompt: str = Field(min_length=10, max_length=4000, description="Description de la scène")
    negative_prompt: Optional[str] = Field(default=None, max_length=1000)
    mode: Literal["rapide", "standard", "qualite"] = "standard"
    aspect: Literal["16:9", "9:16"] = "16:9"
    resolution: Optional[str] = Field(default=None, description="ex. '1280x704' ; défaut selon le mode")
    duration_s: float = Field(default=5.0, ge=presets.MIN_DURATION_S, le=20.0)
    seed: Optional[int] = Field(default=None, ge=0, le=2**63 - 1)
    audio_mode: Literal["natif", "dialogue", "aucun"] = "natif"
    end_silence: bool = Field(default=False, description="Demande un silence après la dernière réplique (mode natif)")
    voices: dict[str, str] = Field(default_factory=dict, description="personnage -> description de la voix")
    dialogue: list[DialogueLine] = Field(default_factory=list, max_length=20)
    title: Optional[str] = Field(default=None, max_length=120)
    music: Optional[MusicSpec] = None
    ambience: Optional[AmbienceSpec] = None
    voice_volume: float = Field(default=1.0, ge=0.0, le=2.0, description="Volume des voix ou du son de la vidéo")

    @field_validator("prompt")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 10:
            raise ValueError("La description doit contenir au moins 10 caractères.")
        return v

    @model_validator(mode="after")
    def _check(self):
        m = presets.model(self.video_model)
        presets.mode_info(self.video_model, self.mode)            # lève ValueError si le mode n'existe pas
        presets.parse_resolution(self.video_model, self.mode, self.aspect, self.resolution)
        if self.audio_mode not in m["audio_modes"]:
            raise ValueError(f"{m['label']} ne propose pas le son « {presets.AUDIO_MODES[self.audio_mode][0]} ».")
        if self.audio_mode != "dialogue" and self.duration_s > m["max_duration"]:
            raise ValueError(f"{m['label']} est limité à {m['max_duration']:g} s par plan.")
        if self.audio_mode == "dialogue":
            if not self.dialogue:
                raise ValueError("Le mode dialogue exige au moins une réplique.")
            missing = sorted({l.character for l in self.dialogue} - set(self.voices))
            if missing:
                raise ValueError(f"Voix manquante pour : {', '.join(missing)}.")
        return self


class Estimate(BaseModel):
    width: int
    height: int
    frames: int
    duration_s: float
    seconds: int
    vram_gb: float
    risk: str
    note: str


class JobOut(BaseModel):
    id: str
    title: Optional[str]
    status: Literal["queued", "running", "succeeded", "failed", "cancelled", "interrupted"]
    step: Optional[str]
    progress: float
    message: Optional[str]
    created_at: str
    started_at: Optional[str]
    finished_at: Optional[str]
    params: dict
    estimate: Optional[dict]
    result: Optional[dict]
    error: Optional[str]
    queue_position: Optional[int] = None


class MixRequest(BaseModel):
    volumes: dict[str, float] = Field(description="piste -> volume (0 à 2), ex. {\"musique\": 0.2}")
