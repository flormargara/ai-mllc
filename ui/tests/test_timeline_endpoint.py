"""What the timeline endpoint tells the page about the raw journal."""

from __future__ import annotations

import json
from pathlib import Path

from mllc_core.operations import Core

STAGES = ["intake", "understand", "observe", "features", "dataset", "model", "deploy"]
KINDS = {"initiative_created", "result_recorded", "decision_recorded", "rule_evaluation_recorded"}


def _timeline(panel) -> dict:
    return panel.get_json("/api/timeline")


def test_the_timeline_lists_every_entry_in_journal_order_with_its_date(demo_panel, demo_project: Path) -> None:
    timeline = _timeline(demo_panel)
    journal = Core(demo_project / ".mllc").journal.read_all()

    assert timeline["status"] == "ok"
    assert [e["seq"] for e in timeline["entries"]] == [e.seq for e in journal]
    assert [e["seq"] for e in timeline["entries"]] == sorted(e["seq"] for e in timeline["entries"])
    assert [e["recorded_at"] for e in timeline["entries"]] == [e.recorded_at for e in journal]
    assert all(e["recorded_at"] for e in timeline["entries"])


def test_the_demo_timeline_has_the_four_entry_kinds(demo_panel) -> None:
    kinds = {e["kind"] for e in _timeline(demo_panel)["entries"]}
    assert kinds == KINDS


def test_every_entry_but_the_first_names_its_stage(demo_panel) -> None:
    entries = _timeline(demo_panel)["entries"]
    assert entries[0]["kind"] == "initiative_created"
    assert entries[0]["stage"] is None
    assert all(e["stage"] in STAGES for e in entries[1:])


def test_decisions_and_evaluations_take_the_stage_of_the_result_they_refer_to(demo_panel) -> None:
    entries = _timeline(demo_panel)["entries"]
    stage_of_result = {e["result_id"]: e["stage"] for e in entries if e["kind"] == "result_recorded"}
    referring = [e for e in entries if e["kind"] in {"decision_recorded", "rule_evaluation_recorded"}]
    assert referring
    for entry in referring:
        assert entry["stage"] == stage_of_result[entry["result_id"]]
    evaluations = [e for e in entries if e["kind"] == "rule_evaluation_recorded"]
    assert {e["stage"] for e in evaluations} == {"features"}


def test_each_kind_carries_what_the_timeline_shows(demo_panel) -> None:
    entries = _timeline(demo_panel)["entries"]
    by_kind = {kind: next(e for e in entries if e["kind"] == kind) for kind in KINDS}

    assert by_kind["result_recorded"]["conclusion"]
    assert by_kind["decision_recorded"]["decision"] == "aceptar"
    assert by_kind["decision_recorded"]["decided_by"] == "data_scientist"
    assert by_kind["rule_evaluation_recorded"]["rule_id"] == "features-as-of-sin-leakage"
    assert by_kind["rule_evaluation_recorded"]["outcome"] == "no_cumple"
    assert by_kind["rule_evaluation_recorded"]["effective_force"] == "bloqueante"
    assert by_kind["initiative_created"]["initiative_id"]


def test_a_decision_without_rationale_is_reported_as_such(demo_panel) -> None:
    decisions = [e for e in _timeline(demo_panel)["entries"] if e["kind"] == "decision_recorded"]
    assert any(d["rationale"] is None for d in decisions)
    assert any(d["rationale"] for d in decisions)


def test_a_new_entry_shows_up_at_the_end(demo_panel, demo_project: Path) -> None:
    before = _timeline(demo_panel)
    core = Core(demo_project / ".mllc")
    core.record_result(
        stage="understand",
        content={"conclusion": "Una revisión posterior de las fuentes."},
        expected_last_seq=core.journal.last_seq(),
    )
    after = _timeline(demo_panel)

    assert len(after["entries"]) == len(before["entries"]) + 1
    assert after["entries"][:-1] == before["entries"]
    last = after["entries"][-1]
    assert (last["kind"], last["stage"]) == ("result_recorded", "understand")
    assert after["fingerprint"] != before["fingerprint"]


def test_the_timeline_fingerprint_matches_the_polling_endpoint(demo_panel) -> None:
    assert _timeline(demo_panel)["fingerprint"] == demo_panel.get_json("/api/seq")["fingerprint"]


def test_an_empty_root_has_an_empty_timeline(empty_panel) -> None:
    timeline = _timeline(empty_panel)
    assert timeline["status"] == "ok"
    assert timeline["entries"] == []


def test_an_unreadable_journal_is_reported_without_a_traceback(demo_panel, demo_project: Path) -> None:
    (demo_project / ".mllc" / "journal" / "000099-result_recorded.json").write_text("{no es json", encoding="utf-8")
    status, _, body = demo_panel.get("/api/timeline")
    assert status == 500
    assert "Traceback" not in body.decode()
    assert json.loads(body)["status"] == "error"
