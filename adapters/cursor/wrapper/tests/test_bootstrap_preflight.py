"""The bootstrap checks its prerequisites before installing anything.

The script runs against a stand-in ``python3`` that reports what the test says
the interpreter is, with a ``PATH`` holding only that stand-in (and optionally
a stand-in ``uv``), so the checks are exercised without touching the real
environment. Every install attempt is logged; a failed check leaves the log
empty.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

BOOTSTRAP = Path(__file__).resolve().parents[2] / "bootstrap.sh"

# Stand-in interpreter. Behavior comes from the environment:
#   FAKE_PY_MINOR  minor version of Python 3 it claims to be
#   FAKE_HAS_PIP   "1" when `python3 -m pip` should work
# Any install or render invocation is appended to FAKE_LOG.
FAKE_PYTHON = """#!/bin/bash
if [ "$1" = "-c" ]; then
    # version probe: the code is passed in $2; evaluate against the fake minor
    case "$2" in
        *version_info*) [ "${FAKE_PY_MINOR}" -ge 12 ]; exit $? ;;
        *) echo "3.${FAKE_PY_MINOR}.0"; exit 0 ;;
    esac
fi
if [ "$1" = "-m" ] && [ "$2" = "pip" ] && [ "$3" = "--version" ]; then
    [ "${FAKE_HAS_PIP}" = "1" ]; exit $?
fi
echo "python3 $*" >> "${FAKE_LOG}"
exit 0
"""

FAKE_UV = """#!/bin/bash
echo "uv $*" >> "${FAKE_LOG}"
exit 0
"""


def _run(tmp_path: Path, *, minor: int, has_pip: bool, has_uv: bool):
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "python3").write_text(FAKE_PYTHON)
    (tools / "python3").chmod(0o755)
    if has_uv:
        (tools / "uv").write_text(FAKE_UV)
        (tools / "uv").chmod(0o755)
    shutil.copy(shutil.which("dirname"), tools / "dirname")
    project = tmp_path / "project"
    project.mkdir()
    log = tmp_path / "install.log"
    log.write_text("")
    env = {
        "PATH": str(tools),
        "FAKE_PY_MINOR": str(minor),
        "FAKE_HAS_PIP": "1" if has_pip else "0",
        "FAKE_LOG": str(log),
        "HOME": str(tmp_path),
    }
    result = subprocess.run(
        [shutil.which("bash"), str(BOOTSTRAP)],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
    )
    return result, log.read_text()


def test_python_older_than_3_12_stops_the_bootstrap_before_installing(tmp_path: Path) -> None:
    result, installs = _run(tmp_path, minor=11, has_pip=True, has_uv=True)

    assert result.returncode != 0
    assert installs == ""
    assert "3.12" in result.stderr
    assert "python" in result.stderr.lower()


def test_missing_uv_and_pip_stops_the_bootstrap_before_installing(tmp_path: Path) -> None:
    result, installs = _run(tmp_path, minor=12, has_pip=False, has_uv=False)

    assert result.returncode != 0
    assert installs == ""
    assert "uv" in result.stderr
    assert "pip" in result.stderr


def test_uv_alone_satisfies_the_installer_check(tmp_path: Path) -> None:
    result, installs = _run(tmp_path, minor=12, has_pip=False, has_uv=True)

    assert result.returncode == 0, result.stderr
    assert "uv pip install" in installs


def test_pip_alone_satisfies_the_installer_check(tmp_path: Path) -> None:
    result, installs = _run(tmp_path, minor=13, has_pip=True, has_uv=False)

    assert result.returncode == 0, result.stderr
    assert "-m pip install" in installs
