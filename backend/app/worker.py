"""File d'attente GPU : une seule tâche à la fois, exécutée en arrière-plan.

- Les tâches restées « running » après un arrêt brutal passent en « interrupted » au démarrage.
- L'annulation d'une tâche en cours envoie /interrupt à ComfyUI ou arrête le processus TTS.
- Chaque fichier produit est vérifié par ffprobe avant que la tâche soit déclarée réussie.
"""
from __future__ import annotations

import asyncio
import json
import logging
import random
import shutil
import time
from pathlib import Path

from sqlalchemy import select

from . import gpu, media, presets
from .config import get_settings
from .db import Job, queued_ids, session, utcnow
from .engines import audio_workflows, ltx_workflow, wan_workflow
from .engines.base import CancelledByUser, VideoEngine
from .events import hub

log = logging.getLogger(__name__)

NODE_LABELS = {
    "ltx25": {"1": "Chargement du modèle vidéo", "2": "Chargement de l'encodeur texte", "5": "Analyse du prompt",
              "42": "Encodage de l'audio du dialogue", "15": "Génération (passe 1)", "31": "Agrandissement latent x2",
              "35": "Affinage (passe 2)", "17": "Décodage de la vidéo", "18": "Décodage de l'audio", "20": "Encodage MP4"},
    "wan22": {"1": "Chargement de l'encodeur texte", "3": "Chargement de l'expert 1 (14B)", "4": "Chargement de l'expert 2 (14B)",
              "9": "Analyse du prompt", "12": "Génération : expert bruit fort", "13": "Génération : expert bruit faible",
              "14": "Décodage de la vidéo", "16": "Encodage MP4"},
}
VIDEO_RANGES = {
    ("ltx25", "rapide"): {"15": (0.10, 0.72), "17": (0.72, 0.80)},
    ("ltx25", "standard"): {"15": (0.10, 0.50), "35": (0.50, 0.72), "17": (0.72, 0.80)},
    ("wan22", "qualite"): {"12": (0.08, 0.42), "13": (0.42, 0.76), "14": (0.76, 0.80)},
}
MUSIC_EXTRA_S, AMBIENCE_EXTRA_S = 15, 10  # mesurés : ~8 s chacun avec chargement


def estimate_dialogue_duration(dialogue: list[dict]) -> float:
    """Avant le TTS, on estime ~14 caractères par seconde + pauses."""
    chars = sum(len(l["text"]) for l in dialogue)
    return round(0.4 + chars / 14.0 + 0.5 * len(dialogue) + 0.6, 1)


def job_estimate(params: dict) -> dict:
    vm, mode = params.get("video_model", "ltx25"), params["mode"]
    w, h = presets.parse_resolution(vm, mode, params["aspect"], params.get("resolution"))
    maxd = presets.model(vm)["max_duration"]
    dur = estimate_dialogue_duration(params["dialogue"]) if params["audio_mode"] == "dialogue" else params["duration_s"]
    dur = min(max(dur, presets.MIN_DURATION_S), maxd)
    frames = presets.duration_to_frames(dur, vm)
    est = presets.estimate(vm, mode, w, h, frames)
    if params["audio_mode"] == "dialogue":
        est["seconds"] += 30  # TTS + démarrage ComfyUI (mesuré : ~40 s à froid)
        est["note"] += " Durée estimée d'après la longueur des répliques."
    if params.get("music"):
        est["seconds"] += MUSIC_EXTRA_S
    if params.get("ambience"):
        est["seconds"] += AMBIENCE_EXTRA_S
    return {"width": w, "height": h, "frames": frames, "duration_s": round(frames / presets.fps(vm), 2), **est}


def _pick(files: list[Path], exts: tuple[str, ...]) -> Path:
    for f in reversed(files):
        if f.suffix.lower() in exts:
            return f
    raise RuntimeError(f"Aucun fichier {'/'.join(exts)} produit par le moteur.")


def build_tracks(p: dict, job_dir: Path, volumes: dict | None = None) -> list[dict]:
    """Liste des pistes à mixer pour une génération, avec leurs volumes (réglages de l'utilisateur prioritaires)."""
    v = volumes or {}
    tracks = []
    if p["audio_mode"] == "dialogue":
        tracks.append({"id": "voix", "label": "Voix", "path": str(job_dir / "dialogue.wav"),
                       "volume": v.get("voix", p.get("voice_volume", 1.0)), "duck": True})
    elif p["audio_mode"] == "natif":
        tracks.append({"id": "son_video", "label": "Son de la vidéo", "source": "video",
                       "volume": v.get("son_video", p.get("voice_volume", 1.0)), "duck": True})
    if p.get("ambience") and (job_dir / "ambiance.flac").is_file():
        tracks.append({"id": "ambiance", "label": "Ambiance et bruitages", "path": str(job_dir / "ambiance.flac"),
                       "volume": v.get("ambiance", p["ambience"]["volume"])})
    if p.get("music") and (job_dir / "musique.flac").is_file():
        tracks.append({"id": "musique", "label": "Musique", "path": str(job_dir / "musique.flac"),
                       "volume": v.get("musique", p["music"]["volume"]), "fade_out": True})
    return tracks


def remix(job_dir: Path, params: dict, result: dict, volumes: dict) -> dict:
    """Refait le mixage (CPU, quelques secondes) sans régénérer la vidéo."""
    tracks = build_tracks(params, job_dir, volumes)
    meta = media.mix(job_dir / "video_raw.mp4", tracks, job_dir / "video.mp4", result["frames"] / result["fps"])
    result = {**result, "media": meta, "tracks": [{k: t[k] for k in ("id", "label", "volume")} for t in tracks],
              "mix_version": result.get("mix_version", 0) + 1}
    result["video_url"] = result["video_url"].split("?")[0] + f"?v={result['mix_version']}"
    return result


class Worker:
    def __init__(self, engine: VideoEngine) -> None:
        self.engine = engine
        self.s = get_settings()
        self._task: asyncio.Task | None = None
        self._wake = asyncio.Event()
        self._stopping = False
        self.current: tuple[str, asyncio.Event] | None = None

    # ---------- cycle de vie ----------
    def recover(self) -> int:
        with session() as db:
            jobs = list(db.scalars(select(Job).where(Job.status == "running")))
            for j in jobs:
                j.status, j.finished_at = "interrupted", utcnow()
                j.message = "Interrompue : l'application a été arrêtée pendant la génération. Relancez-la avec « Réessayer »."
            db.commit()
        if jobs:
            log.warning("%d tâche(s) marquée(s) interrompue(s)", len(jobs))
        return len(jobs)

    async def start(self) -> None:
        self.recover()
        self._task = asyncio.create_task(self._loop(), name="lais-worker")

    async def stop(self) -> None:
        self._stopping = True
        if self.current:
            self.current[1].set()
        self._wake.set()
        if self._task:
            try:
                await asyncio.wait_for(self._task, timeout=60)
            except asyncio.TimeoutError:
                self._task.cancel()

    def notify(self) -> None:
        self._wake.set()

    # ---------- annulation ----------
    def cancel(self, job_id: str) -> str:
        with session() as db:
            j = db.get(Job, job_id)
            if j is None:
                return "absent"
            if j.status == "queued":
                j.status, j.finished_at, j.message = "cancelled", utcnow(), "Annulée avant démarrage."
                db.commit()
                self._publish(j)
                return "cancelled"
            if j.status == "running" and self.current and self.current[0] == job_id:
                self.current[1].set()
                return "cancelling"
            return j.status

    # ---------- boucle ----------
    async def _loop(self) -> None:
        while not self._stopping:
            with session() as db:
                ids = queued_ids(db)
            if not ids:
                self._wake.clear()
                try:
                    await asyncio.wait_for(self._wake.wait(), timeout=2)
                except asyncio.TimeoutError:
                    pass
                continue
            try:
                await self._run(ids[0])
            except Exception:  # ne jamais tuer la boucle
                log.exception("Erreur inattendue dans le worker")

    def _publish(self, j: Job) -> None:
        with session() as db:
            q = queued_ids(db)
        hub.publish({"type": "job", "job": j.to_dict(q.index(j.id) + 1 if j.id in q else None)})

    def _update(self, job_id: str, **fields) -> Job:
        with session() as db:
            j = db.get(Job, job_id)
            for k, v in fields.items():
                setattr(j, k, v)
            db.commit()
            return j

    async def _run(self, job_id: str) -> None:
        cancel = asyncio.Event()
        self.current = (job_id, cancel)
        with session() as db:
            j = db.get(Job, job_id)
            j.status, j.started_at, j.attempts = "running", utcnow(), (j.attempts or 0) + 1
            j.step, j.progress, j.message, j.error = "Préparation", 0.0, None, None
            db.commit()
            params = json.loads(j.params_json)
        self._publish(j)
        log.info("Tâche %s démarrée", job_id)
        sampler = gpu.Sampler()
        mon = asyncio.create_task(self._monitor(sampler))
        t0 = time.time()
        try:
            result = await self._pipeline(job_id, params, cancel, sampler, t0)
            j = self._update(job_id, status="succeeded", progress=1.0, step="Terminé", finished_at=utcnow(),
                             result_json=json.dumps(result, ensure_ascii=False),
                             message=f"Vidéo prête en {result['elapsed_s']} s.")
            log.info("Tâche %s réussie en %.1f s", job_id, result["elapsed_s"])
        except CancelledByUser:
            j = self._update(job_id, status="cancelled", finished_at=utcnow(), message="Annulée par l'utilisateur.")
            log.info("Tâche %s annulée", job_id)
        except Exception as e:
            log.exception("Tâche %s en échec", job_id)
            j = self._update(job_id, status="failed", finished_at=utcnow(), error=str(e)[:4000],
                             message="Échec de la génération, voir le détail de l'erreur.")
        finally:
            mon.cancel()
            self.current = None
        self._publish(j)

    async def _monitor(self, sampler: gpu.Sampler) -> None:
        while True:
            snap = await asyncio.to_thread(gpu.snapshot)
            sampler.add(snap)
            hub.publish({"type": "gpu", "gpu": snap})
            await asyncio.sleep(2)

    async def _pipeline(self, job_id: str, p: dict, cancel: asyncio.Event, sampler: gpu.Sampler, t0: float) -> dict:
        s = self.s
        vm, mode = p.get("video_model", "ltx25"), p["mode"]
        fps = presets.fps(vm)
        w, h = presets.parse_resolution(vm, mode, p["aspect"], p.get("resolution"))
        seed = p.get("seed") if p.get("seed") is not None else random.randint(0, 2**31 - 1)
        job_dir = s.outputs_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        state = {"last_write": 0.0, "progress": 0.0, "step": "Préparation"}

        def set_step(step: str, progress: float | None = None, force: bool = False) -> None:
            state["step"] = step
            if progress is not None:
                state["progress"] = max(state["progress"], min(progress, 0.99))
            now = time.time()
            if force or now - state["last_write"] > 1.0:
                state["last_write"] = now
                self._publish(self._update(job_id, step=state["step"], progress=state["progress"]))
            else:
                hub.publish({"type": "progress", "job_id": job_id, "step": state["step"], "progress": state["progress"]})

        def events_for(labels: dict, ranges: dict):
            def on_event(kind: str, node, value: float, maximum: float) -> None:
                node = str(node) if node is not None else ""
                label = labels.get(node, state["step"])
                lo, hi = ranges.get(node, (None, None))
                if kind == "executing":
                    set_step(label, lo, force=True)
                elif kind == "progress" and lo is not None:
                    set_step(label, lo + (hi - lo) * (value / max(maximum, 1)))
            return on_event

        # 1. Voix (TTS)
        audio_file, timing, duration = None, None, p["duration_s"]
        if p["audio_mode"] == "dialogue":
            set_step("Génération des voix (Qwen3-TTS)", 0.02, force=True)
            s.comfy_input.mkdir(parents=True, exist_ok=True)
            wav = s.comfy_input / f"lais_{job_id}.wav"
            info = await self.engine.tts({"language": "French", "voices": p["voices"],
                                          "lines": [{"character": l["character"], "text": l["text"]} for l in p["dialogue"]]},
                                         wav, job_dir / "dialogue.json", cancel)
            shutil.copy2(wav, job_dir / "dialogue.wav")
            timing = info["repliques"]
            duration = float(info["fin_parole_s"]) + 0.6
            maxd = presets.model(vm)["max_duration"]
            if duration > maxd + 0.01:
                raise RuntimeError(f"Le dialogue dure {duration:.1f} s, au-delà de la limite de {presets.model(vm)['label']} "
                                   f"({maxd:g} s). Raccourcissez les répliques ou choisissez LTX-2.5.")
            if vm == "ltx25":
                audio_file = wav.name
        frames = presets.duration_to_frames(duration, vm)
        length = frames / fps

        # 2. Vidéo
        if vm == "wan22":
            wf = wan_workflow.build(prompt=p["prompt"], negative=p.get("negative_prompt"), width=w, height=h, frames=frames,
                                    fps=fps, seed=seed, filename_prefix=f"lais/{job_id}")
        else:
            wf = ltx_workflow.build(prompt=p["prompt"], negative=p.get("negative_prompt"), width=w, height=h, frames=frames,
                                    fps=fps, seed=seed, mode=mode, filename_prefix=f"lais/{job_id}",
                                    audio_file=audio_file, end_silence=p.get("end_silence", False))
        (job_dir / "workflow.json").write_text(json.dumps(wf, indent=1, ensure_ascii=False), encoding="utf-8")
        set_step("Démarrage du moteur vidéo", 0.05, force=True)
        files = await self.engine.run(wf, events_for(NODE_LABELS[vm], VIDEO_RANGES[(vm, mode)]), cancel)
        shutil.copy2(_pick(files, (".mp4", ".mov", ".mkv", ".webm")), job_dir / "video_raw.mp4")

        # 3. Musique et ambiance
        if p.get("music"):
            set_step("Composition de la musique (ACE-Step)", 0.82, force=True)
            mwf = audio_workflows.music(prompt=p["music"]["prompt"], seconds=round(length + 2, 1), seed=seed,
                                        filename_prefix=f"lais/{job_id}_musique")
            files = await self.engine.run(mwf, events_for({}, {}), cancel)
            shutil.copy2(_pick(files, (".flac", ".wav", ".mp3", ".opus")), job_dir / "musique.flac")
        if p.get("ambience"):
            set_step("Génération de l'ambiance (Stable Audio)", 0.89, force=True)
            awf = audio_workflows.ambience(prompt=p["ambience"]["prompt"], seconds=round(length + 0.5, 1), seed=seed,
                                           filename_prefix=f"lais/{job_id}_ambiance")
            files = await self.engine.run(awf, events_for({}, {}), cancel)
            shutil.copy2(_pick(files, (".flac", ".wav", ".mp3", ".opus")), job_dir / "ambiance.flac")

        # 4. Mixage et vérification
        set_step("Mixage et vérification", 0.95, force=True)
        result = {"video_path": str(job_dir / "video.mp4"), "video_url": f"/api/generations/{job_id}/video",
                  "video_model": vm, "fps": fps, "seed": seed, "width": w, "height": h, "frames": frames, "mix_version": 0}
        result = await asyncio.to_thread(remix, job_dir, p, result, {})
        result["video_url"] = f"/api/generations/{job_id}/video?v=1"
        srt = media.write_srt(timing, job_dir / "sous_titres.srt") if timing else None
        result.update({"subtitles_url": f"/api/generations/{job_id}/subtitles" if srt else None, "dialogue": timing,
                       "elapsed_s": round(time.time() - t0, 1), "gpu": sampler.summary()})
        return result
