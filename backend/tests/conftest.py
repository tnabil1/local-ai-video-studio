"""Configuration des tests : moteur simulé (FFmpeg), dossiers temporaires, aucun GPU requis."""
import os
import sys
import tempfile
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix="lais_tests_"))
os.environ.update({
    "LAIS_ENGINE": "fake",
    "LAIS_DATA_DIR": str(_TMP / "data"),
    "LAIS_AI_ROOT": str(_TMP / "ai"),
    "LAIS_LOGS_DIR": str(_TMP / "logs"),
})
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()


@pytest.fixture
def make_client(tmp_path, monkeypatch):
    """Crée une application neuve (base vide) avec un moteur simulé configurable."""
    from fastapi.testclient import TestClient

    clients = []

    def _make(**engine_kwargs):
        monkeypatch.setenv("LAIS_DB_PATH", str(tmp_path / f"studio_{len(clients)}.db"))
        get_settings.cache_clear()
        from app.engines.fake import FakeEngine
        from app.main import create_app
        eng = FakeEngine(**engine_kwargs)
        c = TestClient(create_app(engine=eng))
        c.__enter__()
        clients.append(c)
        return c, eng

    yield _make
    for c in clients:
        c.__exit__(None, None, None)
    get_settings.cache_clear()
