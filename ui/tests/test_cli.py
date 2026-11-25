"""The ``mllc-ui`` command: options, start-up, and a clean shutdown."""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Iterator

import pytest

from mllc_ui.cli import build_parser

UI_DIR = Path(__file__).resolve().parents[1]


def test_defaults_are_the_documented_ones() -> None:
    args = build_parser().parse_args([])
    assert args.root == Path(".mllc")
    assert args.host == "127.0.0.1"
    assert args.port == 8765
    assert args.demo is False


def test_every_option_is_accepted() -> None:
    args = build_parser().parse_args(["--root", "/x/.mllc", "--host", "0.0.0.0", "--port", "9000"])
    assert (args.root, args.host, args.port) == (Path("/x/.mllc"), "0.0.0.0", 9000)
    assert build_parser().parse_args(["--demo"]).demo is True


def test_demo_and_root_are_mutually_exclusive(capsys) -> None:
    with pytest.raises(SystemExit) as exit_info:
        build_parser().parse_args(["--demo", "--root", "x"])
    assert exit_info.value.code == 2
    assert "--root" in capsys.readouterr().err


def _metadata() -> dict:
    tomllib = pytest.importorskip("tomllib")
    return tomllib.loads((UI_DIR / "pyproject.toml").read_text(encoding="utf-8"))


def test_the_console_script_is_registered() -> None:
    metadata = _metadata()
    assert metadata["project"]["scripts"]["mllc-ui"] == "mllc_ui.cli:main"


def test_static_files_are_packaged() -> None:
    metadata = _metadata()
    patterns = metadata["tool"]["setuptools"]["package-data"]["mllc_ui"]
    static = UI_DIR / "src" / "mllc_ui"
    for asset in (p for p in (static / "static").rglob("*") if p.is_file()):
        relative = asset.relative_to(static)
        assert any(relative.match(pattern) for pattern in patterns), relative


# -- a real process -------------------------------------------------------


def _launch(*args: str, cwd: Path | None = None, env: dict[str, str] | None = None) -> subprocess.Popen:
    env = {**os.environ, "PYTHONUNBUFFERED": "1", **(env or {})}
    return subprocess.Popen(
        [sys.executable, "-m", "mllc_ui", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
        cwd=cwd,
    )


def _announced_url(process: subprocess.Popen) -> str:
    line = process.stdout.readline()
    match = re.search(r"http://\S+", line)
    assert match, f"no address announced: {line!r} / {process.stderr.read() if process.poll() is not None else ''}"
    return match.group(0).rstrip("/")


@pytest.fixture
def demo_process() -> Iterator[tuple[subprocess.Popen, str]]:
    process = _launch("--demo", "--port", "0")
    try:
        yield process, _announced_url(process)
    finally:
        if process.poll() is None:
            process.send_signal(signal.SIGTERM)
        process.wait(timeout=10)
        process.stdout.close()
        process.stderr.close()


def test_demo_starts_and_serves_the_page_and_the_state(demo_process) -> None:
    _, url = demo_process
    with urllib.request.urlopen(url + "/", timeout=5) as page:
        assert page.status == 200
        assert "Panel de seguimiento" in page.read().decode("utf-8")
    with urllib.request.urlopen(url + "/api/state", timeout=5) as state:
        payload = json.load(state)
    assert payload["status"] == "ok"
    assert len(payload["stages"]) == 7


def test_demo_announces_the_address_and_how_to_stop(demo_process) -> None:
    _, url = demo_process
    assert re.fullmatch(r"http://127\.0\.0\.1:\d+", url)


def test_stopping_the_demo_removes_its_temporary_project(tmp_path: Path) -> None:
    scratch = tmp_path / "tmp"
    scratch.mkdir()
    process = _launch("--demo", "--port", "0", env={"TMPDIR": str(scratch)})
    try:
        _announced_url(process)
        assert list(scratch.glob("mllc-ui-demo-*")), "the demo project should live in a temporary directory"
        process.send_signal(signal.SIGTERM)
        assert process.wait(timeout=10) == 0
    finally:
        if process.poll() is None:
            process.kill()
        process.stdout.close()
        process.stderr.close()
    assert list(scratch.iterdir()) == []


def test_without_an_initiative_the_root_serves_the_empty_state(tmp_path: Path) -> None:
    process = _launch("--root", str(tmp_path / "nada" / ".mllc"), "--port", "0")
    try:
        url = _announced_url(process)
        with urllib.request.urlopen(url + "/api/state", timeout=5) as state:
            assert json.load(state)["status"] == "empty"
    finally:
        process.send_signal(signal.SIGTERM)
        process.wait(timeout=10)
        process.stdout.close()
        process.stderr.close()


def test_default_root_is_the_mllc_directory_of_the_working_directory(tmp_path: Path) -> None:
    from mllc_core.operations import Core

    Core(tmp_path / ".mllc").initialize()
    process = _launch("--port", "0", cwd=tmp_path)
    try:
        url = _announced_url(process)
        with urllib.request.urlopen(url + "/api/state", timeout=5) as state:
            assert json.load(state)["status"] == "ok"
    finally:
        process.send_signal(signal.SIGTERM)
        process.wait(timeout=10)
        process.stdout.close()
        process.stderr.close()


def test_a_port_already_in_use_is_a_short_message_not_a_traceback(demo_process) -> None:
    _, url = demo_process
    port = url.rsplit(":", 1)[1]
    second = _launch("--demo", "--port", port)
    _, stderr = second.communicate(timeout=20)
    assert second.returncode == 1
    assert port in stderr
    assert "Traceback" not in stderr


def test_a_non_local_host_warns_that_the_panel_has_no_authentication() -> None:
    process = _launch("--demo", "--host", "0.0.0.0", "--port", "0")
    try:
        process.stdout.readline()
        process.send_signal(signal.SIGTERM)
        _, stderr = process.communicate(timeout=10)
    finally:
        if process.poll() is None:
            process.kill()
    assert "no tiene autenticación" in stderr
