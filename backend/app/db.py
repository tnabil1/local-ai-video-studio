"""Base SQLite (mode WAL) via SQLAlchemy 2.0. Le schéma reste portable vers PostgreSQL."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import Float, Integer, String, Text, create_engine, event, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from .config import get_settings


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Base(DeclarativeBase):
    pass


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    title: Mapped[str | None] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(32), default="video")
    status: Mapped[str] = mapped_column(String(16), index=True)
    step: Mapped[str | None] = mapped_column(String(64))
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    message: Mapped[str | None] = mapped_column(Text)
    params_json: Mapped[str] = mapped_column(Text)
    estimate_json: Mapped[str | None] = mapped_column(Text)
    result_json: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[str] = mapped_column(String(32), default=utcnow, index=True)
    started_at: Mapped[str | None] = mapped_column(String(32))
    finished_at: Mapped[str | None] = mapped_column(String(32))

    def to_dict(self, queue_position: int | None = None) -> dict:
        return {
            "id": self.id, "title": self.title, "status": self.status, "step": self.step,
            "progress": round(self.progress or 0.0, 4), "message": self.message,
            "created_at": self.created_at, "started_at": self.started_at, "finished_at": self.finished_at,
            "params": json.loads(self.params_json), "estimate": json.loads(self.estimate_json) if self.estimate_json else None,
            "result": json.loads(self.result_json) if self.result_json else None, "error": self.error,
            "queue_position": queue_position,
        }


_engine = None
SessionLocal: sessionmaker | None = None


def init_db() -> None:
    global _engine, SessionLocal
    s = get_settings()
    s.db_path.parent.mkdir(parents=True, exist_ok=True)
    _engine = create_engine(f"sqlite:///{s.db_path}", connect_args={"check_same_thread": False})

    @event.listens_for(_engine, "connect")
    def _pragmas(conn, _):
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(_engine)
    SessionLocal = sessionmaker(_engine, expire_on_commit=False)


def session() -> Session:
    assert SessionLocal is not None, "init_db() non appelé"
    return SessionLocal()


def queued_ids(db: Session) -> list[str]:
    return list(db.scalars(select(Job.id).where(Job.status == "queued").order_by(Job.created_at, Job.id)))
