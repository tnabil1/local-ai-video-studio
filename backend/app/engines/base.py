"""Interface commune des moteurs de génération."""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Callable, Protocol

# callback(kind, node, value, maximum) ; kind = "executing" | "progress"
EngineCallback = Callable[[str, str | None, float, float], None]


class EngineError(RuntimeError):
    """Erreur du moteur (workflow refusé, crash, modèle introuvable...)."""


class CancelledByUser(RuntimeError):
    """La tâche a été annulée à la demande de l'utilisateur."""


class VideoEngine(Protocol):
    name: str

    async def start(self) -> None: ...
    async def stop(self) -> None: ...
    async def is_ready(self) -> bool: ...
    async def free_memory(self) -> None: ...
    async def run(self, workflow: dict, on_event: EngineCallback, cancel: asyncio.Event) -> list[Path]: ...
    async def tts(self, request: dict, out_wav: Path, timing_json: Path, cancel: asyncio.Event) -> dict: ...
