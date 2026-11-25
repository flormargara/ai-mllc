from pathlib import Path

import pytest

# The adapter's Copilot directory (contains skills/, instructions/,
# bindings.json, and the local constitution template) — two levels up from
# this tests dir.
ADAPTER_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture
def adapter_dir() -> Path:
    """The real Copilot adapter source directory shipped in this repo."""
    return ADAPTER_DIR


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A fresh, empty target project root for each test."""
    return tmp_path / "project"
