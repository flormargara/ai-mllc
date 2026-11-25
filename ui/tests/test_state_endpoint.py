"""What the state endpoint tells the page about the initiative."""

from __future__ import annotations

import json

STAGES = ["intake", "understand", "observe", "features", "dataset", "model", "deploy"]


def _stage_statuses(state: dict) -> dict[str, str]:
    return {s["stage"]: s["status"] for s in state["stages"]}


def test_state_lists_the_seven_stages_in_order(demo_panel) -> None:
    state = demo_panel.get_json("/api/state")
    assert state["status"] == "ok"
    assert [s["stage"] for s in state["stages"]] == STAGES


def test_demo_stages_show_distinct_states(demo_panel) -> None:
    statuses = _stage_statuses(demo_panel.get_json("/api/state"))
    assert statuses["intake"] == statuses["understand"] == statuses["observe"] == "current"
    assert statuses["features"] == "needs_review"
    assert statuses["model"] == "needs_review"
    assert statuses["dataset"] == "off_path"
    assert statuses["deploy"] == "exploring"
    assert len(set(statuses.values())) >= 4


def test_state_carries_the_current_path_and_the_next_stage(demo_panel) -> None:
    state = demo_panel.get_json("/api/state")
    on_path = [s["stage"] for s in state["stages"] if s["on_path"]]
    assert on_path == ["intake", "understand", "observe"]
    assert len(state["current_path"]) == 3
    assert state["next_recommended_stage"] == "features"
    assert [s["stage"] for s in state["stages"] if s["is_next"]] == ["features"]


def test_state_lists_blockers_with_their_stage(demo_panel) -> None:
    state = demo_panel.get_json("/api/state")
    assert [b["stage"] for b in state["blockers"]] == ["features", "model"]
    assert all(b["result_id"] for b in state["blockers"])


def test_state_answers_match_core_inspect(demo_panel, demo_project) -> None:
    from mllc_core.operations import Core

    view = Core(demo_project / ".mllc").inspect()
    state = demo_panel.get_json("/api/state")
    assert state["initiative_id"] == view.initiative_id
    assert state["last_seq"] == view.last_seq
    assert state["current_path"] == list(view.current_path)
    assert [b["result_id"] for b in state["blockers"]] == list(view.blockers)


def test_root_without_an_initiative_is_an_empty_state_not_an_error(empty_panel) -> None:
    status, _, body = empty_panel.get("/api/state")
    assert status == 200
    assert b"Traceback" not in body
    state = empty_panel.get_json("/api/state")
    assert state["status"] == "empty"
    assert "stages" not in state


def test_an_unreadable_journal_is_reported_without_a_traceback(demo_panel, demo_project) -> None:
    entry = sorted((demo_project / ".mllc" / "journal").glob("*.json"))[0]
    entry.write_text("{ not json", encoding="utf-8")
    status, _, body = demo_panel.get("/api/state")
    assert status == 500
    assert b"Traceback" not in body
    assert json.loads(body)["status"] == "error"
