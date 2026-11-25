from pathlib import Path

import pytest

from mllc_core.operations import Core


@pytest.fixture
def core(tmp_path: Path) -> Core:
    return Core(tmp_path / ".mllc")
