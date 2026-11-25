from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "assets"))
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture(autouse=True)
def explicit_athena_context(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("PROJECT_NAME", "athena-lake-explorer-tests")
    monkeypatch.setenv("ATHENA_CATALOG", "AwsDataCatalog")
