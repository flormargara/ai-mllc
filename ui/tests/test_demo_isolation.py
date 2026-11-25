"""The demo builder is confined to its destination directory."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from mllc_core.operations import Core
from mllc_ui.demo import build_demo_project


def _snapshot(directory: Path) -> dict[str, bytes]:
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }


def _project_shape(root: Path) -> list[tuple[str, str, str]]:
    view = Core(root / ".mllc").inspect()
    return [
        (r.stage, r.selection, r.validity)
        for results in view.results_by_stage.values()
        for r in results
    ]


def test_two_calls_build_independent_projects(tmp_path: Path) -> None:
    first = build_demo_project(tmp_path / "uno")
    second = build_demo_project(tmp_path / "dos")

    assert first != second
    one, two = Core(first / ".mllc").inspect(), Core(second / ".mllc").inspect()
    assert one.initiative_id != two.initiative_id
    assert _project_shape(first) == _project_shape(second)

    # Each journal only holds its own entries: same number of entries, and no
    # result id is shared between the two projects.
    ids_one = {r.result_id for s in one.results_by_stage.values() for r in s}
    ids_two = {r.result_id for s in two.results_by_stage.values() for r in s}
    assert ids_one and ids_two and not ids_one & ids_two
    assert one.last_seq == two.last_seq


def test_a_second_call_leaves_the_first_project_untouched(tmp_path: Path) -> None:
    first = build_demo_project(tmp_path / "uno")
    before = _snapshot(first)
    build_demo_project(tmp_path / "dos")
    assert _snapshot(first) == before


def test_no_mllc_outside_the_destination_is_touched(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # A user's real project sits in the parent of the destination and in the
    # working directory, each with its own ``.mllc/`` and artifacts.
    parent = tmp_path / "proyecto-real"
    cwd = tmp_path / "cwd"
    for base in (parent, cwd):
        (base / ".mllc" / "journal").mkdir(parents=True)
        (base / ".mllc" / "journal" / "000001-initiative_created.json").write_text("{}", encoding="utf-8")
        (base / "mllc-artifacts").mkdir()
        (base / "mllc-artifacts" / "nota.md").write_text("mía", encoding="utf-8")
    monkeypatch.chdir(cwd)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    before = (_snapshot(parent), _snapshot(cwd))

    root = build_demo_project(parent / "demo")

    outside_demo = {k: v for k, v in _snapshot(parent).items() if not k.startswith("demo/")}
    assert (outside_demo, _snapshot(cwd)) == before
    assert root == parent / "demo"
    assert not (tmp_path / "home").exists()


def test_a_destination_that_already_holds_a_journal_is_refused(tmp_path: Path) -> None:
    existing = tmp_path / "real"
    (existing / ".mllc").mkdir(parents=True)
    before = _snapshot(existing)
    with pytest.raises(FileExistsError):
        build_demo_project(existing)
    assert _snapshot(existing) == before
    assert os.listdir(existing / ".mllc") == []


def test_the_destination_is_created_when_missing_and_accepts_str(tmp_path: Path) -> None:
    root = build_demo_project(str(tmp_path / "a" / "b" / "demo"))
    assert isinstance(root, Path) and (root / ".mllc").is_dir()
