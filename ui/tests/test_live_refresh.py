"""A new journal entry changes what the polling endpoints report."""

from __future__ import annotations

from pathlib import Path

from mllc_core.operations import Core


def _record_understand_revision(project: Path) -> None:
    core = Core(project / ".mllc")
    core.record_result(
        stage="understand",
        content={"conclusion": "Una revisión posterior de las fuentes."},
        expected_last_seq=core.journal.last_seq(),
    )


def test_seq_reports_the_last_journal_sequence(demo_panel, demo_project: Path) -> None:
    seq = demo_panel.get_json("/api/seq")
    assert seq["last_seq"] == Core(demo_project / ".mllc").journal.last_seq()
    assert seq["fingerprint"]


def test_a_new_entry_changes_the_fingerprint_and_the_state(demo_panel, demo_project: Path) -> None:
    before_seq = demo_panel.get_json("/api/seq")
    before_state = demo_panel.get_json("/api/state")
    assert before_state["fingerprint"] == before_seq["fingerprint"]

    _record_understand_revision(demo_project)

    after_seq = demo_panel.get_json("/api/seq")
    after_state = demo_panel.get_json("/api/state")
    assert after_seq["fingerprint"] != before_seq["fingerprint"]
    assert after_seq["last_seq"] == before_seq["last_seq"] + 1
    assert after_state["fingerprint"] == after_seq["fingerprint"]
    assert after_state["last_seq"] == after_seq["last_seq"]
    understand = next(s for s in after_state["stages"] if s["stage"] == "understand")
    assert understand["result_count"] == 2


def test_an_empty_root_becomes_a_tracked_initiative_without_restarting(empty_panel, tmp_path: Path) -> None:
    assert empty_panel.get_json("/api/state")["status"] == "empty"
    before = empty_panel.get_json("/api/seq")

    Core(tmp_path / "vacio" / ".mllc").initialize()

    assert empty_panel.get_json("/api/seq")["fingerprint"] != before["fingerprint"]
    state = empty_panel.get_json("/api/state")
    assert state["status"] == "ok"
    assert {s["status"] for s in state["stages"]} == {"pending"}
    assert state["next_recommended_stage"] == "intake"
