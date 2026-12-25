"""Moteur de test : produit de vrais fichiers MP4/FLAC/WAV avec FFmpeg, sans GPU ni modèle.

Utilisé uniquement par les tests automatiques (LAIS_ENGINE=fake). Jamais présenté comme un moteur réel.
"""
from __future__ import annotations

import asyncio
import json
import subprocess
from pathlib import Path

from ..config import get_settings
from .base import CancelledByUser, EngineCallback, EngineError


def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)


class FakeEngine:
    name = "fake"

    def __init__(self, step_delay: float = 0.05, fail: bool = False) -> None:
        self.s = get_settings()
        self.step_delay = step_delay
        self.fail = fail
        self.runs: list[dict] = []

    async def start(self) -> None: ...
    async def stop(self) -> None: ...
    async def is_ready(self) -> bool: return True
    async def free_memory(self) -> None: ...

    async def _steps(self, nodes, on_event, cancel):
        for node in nodes:
            on_event("executing", node, 0, 1)
            for i in range(1, 5):
                if cancel.is_set():
                    raise CancelledByUser()
                await asyncio.sleep(self.step_delay)
                on_event("progress", node, i, 4)

    async def run(self, workflow: dict, on_event: EngineCallback, cancel: asyncio.Event) -> list[Path]:
        self.runs.append(workflow)
        types = {n["class_type"] for n in workflow.values()}
        save = next(n for n in workflow.values() if n["class_type"] in ("SaveVideo", "SaveAudio"))
        prefix = save["inputs"]["filename_prefix"]
        if "SaveAudio" in types:
            await self._steps(["6"], on_event, cancel)
            sec = next(n["inputs"]["seconds"] for n in workflow.values() if "seconds" in n["inputs"])
            out = self.s.comfy_output / f"{prefix}_00001_.flac"
            out.parent.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(_ff, "-f", "lavfi", "-i", f"sine=frequency=220:duration={sec}", "-ac", "2", str(out))
            return [out]
        if "EmptyHunyuanLatentVideo" in types:  # Wan 2.2
            await self._steps(["12", "13"], on_event, cancel)
            lat = workflow["11"]["inputs"]
            w, h, frames, fps, audio = lat["width"], lat["height"], lat["length"], workflow["15"]["inputs"]["fps"], False
        else:                                    # LTX-2.5
            await self._steps(["1", "15"] + (["35"] if "35" in workflow else []), on_event, cancel)
            lat = workflow["8"]["inputs"]
            scale = 2 if "35" in workflow else 1
            w, h, frames, fps, audio = lat["width"] * scale, lat["height"] * scale, lat["length"], workflow["7"]["inputs"]["frame_rate"], True
        if self.fail:
            raise EngineError("Échec simulé")
        out = self.s.comfy_output / f"{prefix}_00001_.mp4"
        out.parent.mkdir(parents=True, exist_ok=True)
        dur = frames / fps
        args = ["-f", "lavfi", "-i", f"testsrc=size={w}x{h}:rate={fps}:duration={dur}"]
        if audio:
            args += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={dur}", "-c:a", "aac", "-shortest"]
        await asyncio.to_thread(_ff, *args, "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out))
        return [out]

    async def tts(self, request: dict, out_wav: Path, timing_json: Path, cancel: asyncio.Event) -> dict:
        lines, t, timing = request["lines"], 0.4, []
        for l in lines:
            timing.append({"personnage": l["character"], "texte": l["text"], "debut_s": round(t, 2), "fin_s": round(t + 1.0, 2)})
            t += 1.5
        total = t + 1.5
        await asyncio.to_thread(_ff, "-f", "lavfi", "-i", f"sine=frequency=330:duration={total}", str(out_wav))
        info = {"wav": str(out_wav), "sample_rate": 44100, "duree_totale_s": total, "fin_parole_s": timing[-1]["fin_s"], "repliques": timing}
        timing_json.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        return info
