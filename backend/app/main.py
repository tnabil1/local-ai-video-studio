"""API FastAPI de LOCAL AI VIDEO STUDIO.

Lancement :  .venv\\Scripts\\python.exe -m uvicorn app.main:app --app-dir backend --port 8000
Documentation interactive : http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import asyncio
import json
import logging
import shutil
import uuid
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from . import __version__, gpu, model_registry, presets
from .config import get_settings
from .db import Job, init_db, queued_ids, session
from .events import hub
from .logging_setup import setup_logging
from .schemas import Estimate, GenerationCreate, JobOut, MixRequest
from .worker import Worker, job_estimate, remix

log = logging.getLogger(__name__)


def _quiet_windows_disconnects(loop: asyncio.AbstractEventLoop) -> None:
    """Sous Windows, un navigateur qui ferme une connexion (ex. lecture vidéo) produit un
    ConnectionResetError [WinError 10054] sans conséquence : on ne le journalise plus comme une erreur."""
    previous = loop.get_exception_handler()

    def handler(lp, ctx):
        if isinstance(ctx.get("exception"), (ConnectionResetError, ConnectionAbortedError)):
            return
        if previous:
            previous(lp, ctx)
        else:
            lp.default_exception_handler(ctx)

    loop.set_exception_handler(handler)


def _make_engine():
    if get_settings().engine == "fake":
        from .engines.fake import FakeEngine
        return FakeEngine()
    from .engines.comfyui import ComfyUIEngine
    return ComfyUIEngine()


def create_app(engine=None) -> FastAPI:
    eng = engine or _make_engine()
    worker = Worker(eng)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        setup_logging()
        _quiet_windows_disconnects(asyncio.get_running_loop())
        init_db()
        await worker.start()
        log.info("Backend %s démarré (moteur : %s)", __version__, eng.name)
        yield
        await worker.stop()
        await eng.stop()

    app = FastAPI(title="LOCAL AI VIDEO STUDIO", version=__version__, lifespan=lifespan)
    app.state.worker, app.state.engine = worker, eng
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                       allow_methods=["*"], allow_headers=["*"])

    def _job_out(j: Job, db) -> dict:
        q = queued_ids(db)
        return j.to_dict(q.index(j.id) + 1 if j.id in q else None)

    @app.get("/api/health")
    async def health():
        return {"status": "ok", "version": __version__, "engine": eng.name, "engine_running": await eng.is_ready()}

    @app.get("/api/system")
    async def system():
        s = get_settings()
        def disk(p):
            try:
                u = shutil.disk_usage(p)
                return {"path": str(p), "free_gb": round(u.free / 1e9, 1), "total_gb": round(u.total / 1e9, 1)}
            except Exception:
                return {"path": str(p), "free_gb": None}
        with session() as db:
            nq = len(queued_ids(db))
        cur = worker.current[0] if worker.current else None
        return {"gpu": await asyncio.to_thread(gpu.snapshot), "disks": [disk(s.data_dir), disk(s.ai_root)],
                "queue": {"waiting": nq, "running": cur}}

    @app.get("/api/models")
    async def models():
        m = await asyncio.to_thread(model_registry.scan)
        return {"models": m, "capabilities": model_registry.capabilities(m)}

    @app.get("/api/presets")
    async def get_presets():
        return presets.catalog()

    @app.post("/api/estimate", response_model=Estimate)
    async def estimate(req: GenerationCreate):
        return job_estimate(req.model_dump())

    @app.post("/api/generations", response_model=JobOut, status_code=201)
    async def create_generation(req: GenerationCreate):
        caps = model_registry.capabilities()
        params = req.model_dump()
        for n in model_registry.required_features(params):
            if not caps["features"].get(n):
                raise HTTPException(409, detail=caps["reasons"].get(n, f"Option {n} indisponible."))
        job = Job(id=str(uuid.uuid4()), title=req.title or req.prompt[:60], status="queued", progress=0.0,
                  params_json=json.dumps(params, ensure_ascii=False),
                  estimate_json=json.dumps(job_estimate(params), ensure_ascii=False),
                  message="En attente du GPU.")
        with session() as db:
            db.add(job)
            db.commit()
            out = _job_out(job, db)
        hub.publish({"type": "job", "job": out})
        worker.notify()
        return out

    @app.get("/api/generations", response_model=list[JobOut])
    async def list_generations(status: Optional[str] = None, limit: int = Query(50, ge=1, le=500)):
        with session() as db:
            stmt = select(Job).order_by(Job.created_at.desc()).limit(limit)
            if status:
                stmt = stmt.where(Job.status == status)
            return [_job_out(j, db) for j in db.scalars(stmt)]

    def _get(job_id: str) -> Job:
        with session() as db:
            j = db.get(Job, job_id)
        if j is None:
            raise HTTPException(404, detail="Génération introuvable.")
        return j

    @app.get("/api/generations/{job_id}", response_model=JobOut)
    async def get_generation(job_id: str):
        j = _get(job_id)
        with session() as db:
            return _job_out(j, db)

    @app.post("/api/generations/{job_id}/cancel")
    async def cancel_generation(job_id: str):
        _get(job_id)
        return {"result": worker.cancel(job_id)}

    @app.post("/api/generations/{job_id}/retry", response_model=JobOut, status_code=201)
    async def retry_generation(job_id: str):
        j = _get(job_id)
        if j.status not in ("failed", "interrupted", "cancelled"):
            raise HTTPException(409, detail="Seule une génération échouée, interrompue ou annulée peut être relancée.")
        return await create_generation(GenerationCreate(**json.loads(j.params_json)))

    @app.get("/api/generations/{job_id}/video")
    async def video(job_id: str):
        j = _get(job_id)
        res = json.loads(j.result_json) if j.result_json else None
        if not res:
            raise HTTPException(404, detail="Pas encore de vidéo pour cette génération.")
        return FileResponse(res["video_path"], media_type="video/mp4", filename=f"{job_id}.mp4",
                            headers={"Cache-Control": "no-store"})

    @app.post("/api/generations/{job_id}/mix", response_model=JobOut)
    async def remix_generation(job_id: str, req: MixRequest):
        j = _get(job_id)
        if j.status != "succeeded" or not j.result_json:
            raise HTTPException(409, detail="Le mixage n'est possible que sur une génération terminée.")
        bad = {k: v for k, v in req.volumes.items() if not 0 <= v <= 2}
        if bad:
            raise HTTPException(422, detail="Chaque volume doit être compris entre 0 et 2.")
        job_dir = get_settings().outputs_dir / job_id
        if not (job_dir / "video_raw.mp4").is_file():
            raise HTTPException(409, detail="Cette génération date d'avant le mixage multipiste : relancez-la pour pouvoir la remixer.")
        try:
            res = await asyncio.to_thread(remix, job_dir, json.loads(j.params_json), json.loads(j.result_json), req.volumes)
        except Exception as e:
            raise HTTPException(500, detail=str(e))
        with session() as db:
            jj = db.get(Job, job_id)
            jj.result_json = json.dumps(res, ensure_ascii=False)
            db.commit()
            out = _job_out(jj, db)
        hub.publish({"type": "job", "job": out})
        return out

    @app.get("/api/generations/{job_id}/subtitles")
    async def subtitles(job_id: str):
        p = get_settings().outputs_dir / job_id / "sous_titres.srt"
        if not p.is_file():
            raise HTTPException(404, detail="Pas de sous-titres pour cette génération.")
        return FileResponse(p, media_type="application/x-subrip", filename=f"{job_id}.srt")

    @app.websocket("/ws")
    async def ws(websocket: WebSocket):
        await websocket.accept()
        q = hub.subscribe()
        try:
            await websocket.send_json({"type": "hello", "version": __version__})
            while True:
                await websocket.send_json(await q.get())
        except WebSocketDisconnect:
            pass
        finally:
            hub.unsubscribe(q)

    # Interface React compilée (frontend/dist), servie à la racine : http://127.0.0.1:8000/
    dist = get_settings().project_root / "frontend" / "dist"
    if (dist / "index.html").is_file():
        app.mount("/", StaticFiles(directory=dist, html=True), name="interface")
    else:
        @app.get("/")
        async def no_ui():
            return {"message": "Interface non compilée : frontend/dist introuvable. L'API reste disponible sur /docs."}

    return app


app = create_app()
