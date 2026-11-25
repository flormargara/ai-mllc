"""The page's scripts, exercised under Node (skipped where Node is absent)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

JS_DIR = Path(__file__).resolve().parent / "js"
NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
@pytest.mark.parametrize("script", sorted(JS_DIR.glob("*.test.mjs")), ids=lambda p: p.name)
def test_node_suite(script: Path) -> None:
    result = subprocess.run([NODE, "--test", str(script)], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
