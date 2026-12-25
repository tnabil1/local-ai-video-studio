"""Moteur de production : ComfyUI exécuté en processus séparé, piloté par son API HTTP + WebSocket."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import subprocess
import sys
import uuid
from pathlib import Path

import httpx
import websockets

from ..config import get_settings
from .base import CancelledByUser, EngineCallback, EngineError

log = logging.getLogger(__name__)


class ComfyUIEngine:
    name = "comfyui"

    def __init__(self) -> None:
        self.s = get_settings()
        self.proc: subprocess.Popen | None = None
        self._log_file = None
        self._lock = asyncio.Lock()

    def _client(self, timeout: float = 30) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=self.s.comfy_url, timeout=timeout)

    async def is_ready(self) -> bool:
        try:
            async with self._client(3) as c:
                return (await c.get("/system_stats")).status_code == 200
        except Exception:
            return False

    async def start(self) -> None:
        async with self._lock:
            if await self.is_ready():
                return
            if not self.s.comfy_python.is_file():
                raise EngineError(f"Python de ComfyUI introuvable : {self.s.comfy_python}. "
                                  "Lancez scripts\\phase2_etapeA_comfyui.ps1.")
            self.s.logs_dir.mkdir(parents=True, exist_ok=True)
            self._log_file = open(self.s.logs_dir / "comfyui.log", "a", encoding="utf-8", errors="replace")
            flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            cmd = [str(self.s.comfy_python), "main.py", "--listen", self.s.comfy_host, "--port", str(self.s.comfy_port),
                   "--output-directory", str(self.s.comfy_output), "--disable-auto-launch"]
            log.info("Démarrage de ComfyUI : %s", " ".join(cmd))
            self.proc = subprocess.Popen(cmd, cwd=self.s.comfy_dir, stdout=self._log_file, stderr=subprocess.STDOUT,
                                         env=dict(os.environ, PYTHONIOENCODING="utf-8"), creationflags=flags)
            for _ in range(150):
                if self.proc.poll() is not None:
                    raise EngineError(f"ComfyUI s'est arrêté au démarrage (code {self.proc.returncode}), voir logs\\comfyui.log")
                if await self.is_ready():
                    log.info("ComfyUI prêt")
                    return
                await asyncio.sleep(2)
            raise EngineError("ComfyUI n'a pas répondu en 5 minutes.")

    async def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            log.info("Arrêt de ComfyUI")
            self.proc.terminate()
            try:
                await asyncio.to_thread(self.proc.wait, 30)
            except Exception:
                self.proc.kill()
        self.proc = None
        if self._log_file:
            self._log_file.close()
            self._log_file = None

    async def free_memory(self) -> None:
        if not await self.is_ready():
            return
        async with self._client() as c:
            await c.post("/free", json={"unload_models": True, "free_memory": True})
        await asyncio.sleep(2)

    async def run(self, workflow: dict, on_event: EngineCallback, cancel: asyncio.Event) -> list[Path]:
        await self.start()
        cid = uuid.uuid4().hex
        ws_url = f"ws://{self.s.comfy_host}:{self.s.comfy_port}/ws?clientId={cid}"
        async with self._client() as c, websockets.connect(ws_url, max_size=None, open_timeout=30) as ws:
            r = await c.post("/prompt", json={"prompt": workflow, "client_id": cid})
            if r.status_code != 200:
                raise EngineError("Workflow refusé par ComfyUI : " + r.text[:3000])
            pid = r.json()["prompt_id"]
            log.info("Workflow envoyé, prompt_id=%s", pid)
            while True:
                if cancel.is_set():
                    await c.post("/interrupt")
                    raise CancelledByUser()
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=2)
                except asyncio.TimeoutError:
                    if self.proc is not None and self.proc.poll() is not None:
                        raise EngineError(f"ComfyUI s'est arrêté pendant la génération (code {self.proc.returncode}).")
                    continue
                if isinstance(raw, bytes):
                    continue  # aperçus binaires
                m = json.loads(raw)
                t, d = m.get("type"), m.get("data") or {}
                if d.get("prompt_id") not in (None, pid):
                    continue
                if t == "progress":
                    on_event("progress", d.get("node"), float(d.get("value", 0)), float(d.get("max", 1) or 1))
                elif t == "executing":
                    if d.get("node") is None and d.get("prompt_id") == pid:
                        break
                    on_event("executing", d.get("node"), 0, 1)
                elif t == "execution_success" and d.get("prompt_id") == pid:
                    break
                elif t == "execution_error":
                    raise EngineError(f"{d.get('node_type')} (noeud {d.get('node_id')}) : {d.get('exception_message')}")
                elif t == "execution_interrupted":
                    raise CancelledByUser()
            hist = (await c.get(f"/history/{pid}")).json().get(pid, {})
        files = [self.s.comfy_output / f.get("subfolder", "") / f["filename"]
                 for out in hist.get("outputs", {}).values() for key in ("videos", "audio", "images", "gifs")
                 for f in out.get(key, []) if f.get("type", "output") == "output"]
        if not files:
            raise EngineError("ComfyUI n'a renvoyé aucun fichier.")
        return files

    async def tts(self, request: dict, out_wav: Path, timing_json: Path, cancel: asyncio.Event) -> dict:
        if not self.s.tts_python.is_file():
            raise EngineError(f"Environnement TTS introuvable : {self.s.tts_python}. Lancez scripts\\phase2_etapeE_dialogue_tts.ps1.")
        req_path = timing_json.with_name("tts_request.json")
        req_path.write_text(json.dumps(request, ensure_ascii=False, indent=2), encoding="utf-8")
        await self.free_memory()  # libère la VRAM tenue par ComfyUI avant de charger le TTS
        cmd = [str(self.s.tts_python), str(self.s.tts_script), "--input", str(req_path),
               "--output", str(out_wav), "--timing", str(timing_json)]
        log.info("TTS : %s", " ".join(cmd))
        # subprocess.Popen (et non asyncio) : fonctionne quel que soit la boucle asyncio utilisée sous Windows.
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=flags,
                                env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        wait = asyncio.create_task(asyncio.to_thread(proc.communicate))
        while not wait.done():
            if cancel.is_set():
                proc.kill()
                raise CancelledByUser()
            await asyncio.sleep(0.5)
        out = (wait.result()[0] or b"").decode("utf-8", "replace")
        (timing_json.with_name("tts.log")).write_text(out, encoding="utf-8")
        if proc.returncode != 0 or not timing_json.is_file():
            raise EngineError("Échec du TTS : " + out[-2000:])
        return json.loads(timing_json.read_text(encoding="utf-8"))
