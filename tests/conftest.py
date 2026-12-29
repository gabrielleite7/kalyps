import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "backend"))


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    """Cada teste usa banco, socket e documentos próprios."""
    for var in ("DATA", "RUNTIME", "DOCS"):
        monkeypatch.setenv(f"KALYPS_{var}", str(tmp_path / var.lower()))
    from kalyps import db

    yield tmp_path
    db.dispose()
