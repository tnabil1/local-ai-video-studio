"""Journalisation : console + fichier tournant logs/backend.log."""
import logging
from logging.handlers import RotatingFileHandler

from .config import get_settings


def setup_logging() -> None:
    s = get_settings()
    s.logs_dir.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    if any(getattr(h, "_lais", False) for h in root.handlers):
        return
    fmt = logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
    fh = RotatingFileHandler(s.logs_dir / "backend.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8")
    fh.setFormatter(fmt); fh._lais = True
    ch = logging.StreamHandler(); ch.setFormatter(fmt); ch._lais = True
    root.addHandler(fh); root.addHandler(ch)
    root.setLevel(logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
