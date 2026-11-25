"""The polling fingerprint covers the journal and the artifacts the panel shows."""

from __future__ import annotations

import os
from pathlib import Path

from mllc_core.operations import Core

from conftest import ref, write_legacy_intake
from mllc_ui import live_fingerprint

INTAKE_BRIEF = "mllc-artifacts/intake/brief.md"


def _token(project: Path) -> str:
    return live_fingerprint.snapshot(project / ".mllc").token


def _rewrite(path: Path, text: str) -> None:
    """Change a file and make sure its modification time moves, whatever the clock."""
    before = path.stat().st_mtime_ns
    path.write_text(text, encoding="utf-8")
    if path.stat().st_mtime_ns == before:
        os.utime(path, ns=(before + 1_000_000_000, before + 1_000_000_000))


def _project_with_brief(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    (project / "mllc-artifacts" / "intake").mkdir(parents=True)
    (project / INTAKE_BRIEF).write_text("# Brief\n", encoding="utf-8")
    core = Core(project / ".mllc")
    core.initialize()
    core.record_result(
        stage="intake",
        content={"conclusion": "Alcance acordado."},
        artifact_refs=(ref(INTAKE_BRIEF),),
        expected_last_seq=core.journal.last_seq(),
    )
    return project


def test_the_fingerprint_is_stable_while_nothing_changes(demo_project: Path) -> None:
    assert _token(demo_project) == _token(demo_project)


def test_it_reports_the_last_journal_sequence(demo_project: Path) -> None:
    snapshot = live_fingerprint.snapshot(demo_project / ".mllc")
    assert snapshot.last_seq == Core(demo_project / ".mllc").journal.last_seq()


def test_editing_a_referenced_artifact_changes_the_fingerprint(tmp_path: Path) -> None:
    project = _project_with_brief(tmp_path)
    before = _token(project)
    _rewrite(project / INTAKE_BRIEF, "# Brief\n\nUna línea nueva.\n")
    assert _token(project) != before


def test_a_change_of_size_alone_changes_the_fingerprint(tmp_path: Path) -> None:
    project = _project_with_brief(tmp_path)
    brief = project / INTAKE_BRIEF
    before = _token(project)
    stamp = brief.stat().st_mtime_ns
    brief.write_text("# Brief\n\nMás texto.\n", encoding="utf-8")
    os.utime(brief, ns=(stamp, stamp))  # same modification time, different size
    assert _token(project) != before


def test_appending_to_an_unreferenced_artifact_changes_the_fingerprint(demo_project: Path) -> None:
    notes = demo_project / "mllc-artifacts" / "features" / "auditoria" / "notas.md"
    assert notes.is_file()
    before = _token(demo_project)
    _rewrite(notes, notes.read_text(encoding="utf-8") + "\nOtra nota.\n")
    assert _token(demo_project) != before


def test_a_new_file_in_a_stage_directory_changes_the_fingerprint(demo_project: Path) -> None:
    before = _token(demo_project)
    created = demo_project / "mllc-artifacts" / "model" / "log_experimentos.log"
    created.parent.mkdir(parents=True, exist_ok=True)
    created.write_text("corrida 1\n", encoding="utf-8")
    assert _token(demo_project) != before


def test_a_new_journal_entry_changes_the_fingerprint(tmp_path: Path) -> None:
    project = _project_with_brief(tmp_path)
    before = _token(project)
    core = Core(project / ".mllc")
    core.record_result(
        stage="intake", content={"conclusion": "Otra."}, expected_last_seq=core.journal.last_seq()
    )
    assert _token(project) != before


def test_a_referenced_file_that_disappears_changes_the_fingerprint_without_failing(tmp_path: Path) -> None:
    project = _project_with_brief(tmp_path)
    before = _token(project)
    (project / INTAKE_BRIEF).unlink()
    after = _token(project)
    assert after != before
    assert after == _token(project)


def test_references_to_missing_or_unsafe_files_are_tolerated(tmp_path: Path) -> None:
    project = tmp_path / "project"
    core = Core(project / ".mllc")
    core.initialize()
    core.record_result(
        stage="intake",
        content={"conclusion": "Alcance."},
        artifact_refs=tuple(ref(p) for p in ("mllc-artifacts/intake/no_existe.md", "../fuera.md", "/etc/passwd")),
        expected_last_seq=core.journal.last_seq(),
    )
    assert _token(project) == _token(project)


def test_previous_schema_references_of_any_form_are_tolerated(tmp_path: Path) -> None:
    project = tmp_path / "project"
    write_legacy_intake(project / ".mllc", ["mllc-artifacts/intake/no_existe.md", "../fuera.md", "/etc/passwd", 42])
    assert _token(project) == _token(project)


def test_without_an_initiative_the_fingerprint_still_answers(tmp_path: Path) -> None:
    snapshot = live_fingerprint.snapshot(tmp_path / "vacio" / ".mllc")
    assert snapshot.last_seq == 0
    before = snapshot.token
    Core(tmp_path / "vacio" / ".mllc").initialize()
    assert live_fingerprint.snapshot(tmp_path / "vacio" / ".mllc").token != before


# -- over HTTP -------------------------------------------------------------


def test_the_polling_endpoint_notices_an_artifact_change_without_a_journal_entry(demo_panel, demo_project: Path) -> None:
    before = demo_panel.get_json("/api/seq")
    notes = demo_project / "mllc-artifacts" / "features" / "auditoria" / "notas.md"
    _rewrite(notes, notes.read_text(encoding="utf-8") + "\nOtra nota.\n")

    after = demo_panel.get_json("/api/seq")
    assert after["last_seq"] == before["last_seq"]
    assert after["fingerprint"] != before["fingerprint"]


def test_every_payload_carries_the_fingerprint_the_polling_endpoint_reports(demo_panel, demo_project: Path) -> None:
    notes = demo_project / "mllc-artifacts" / "features" / "auditoria" / "notas.md"
    _rewrite(notes, notes.read_text(encoding="utf-8") + "\nOtra nota.\n")

    token = demo_panel.get_json("/api/seq")["fingerprint"]
    assert demo_panel.get_json("/api/state")["fingerprint"] == token
    assert demo_panel.get_json("/api/timeline")["fingerprint"] == token
    assert demo_panel.get_json("/api/stage/features")["fingerprint"] == token
    assert demo_panel.get_json("/api/artifacts/features")["fingerprint"] == token


def test_the_polling_endpoint_is_stable_while_nothing_changes(demo_panel) -> None:
    assert demo_panel.get_json("/api/seq") == demo_panel.get_json("/api/seq")
