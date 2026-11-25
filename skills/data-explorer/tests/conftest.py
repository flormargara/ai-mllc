from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "assets"))
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture(autouse=True)
def default_duckdb_context(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test starts from the default engine, with no project configuration."""
    for name in ("DATA_ENGINE", "DATA_DUCKDB_PATH", "DATA_SETUP_SQL", "DATA_URL"):
        monkeypatch.delenv(name, raising=False)
