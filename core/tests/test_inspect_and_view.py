from mllc_core.operations import Core


def _close_stage(core: Core, stage: str, decision: str = "aceptar") -> str:
    seq = core.journal.last_seq()
    result = core.record_result(stage=stage, content={"conclusion": f"{stage} fixture"}, expected_last_seq=seq)
    seq = core.journal.last_seq()
    core.decide(result_id=result["result_id"], decision=decision, decided_by="data_scientist", expected_last_seq=seq)
    return result["result_id"]


def test_inspect_reconstructs_view_without_cache(core: Core) -> None:
    core.initialize()
    r1 = _close_stage(core, "intake")

    view = core.inspect()
    assert view.current_path == (r1,)
    assert view.next_recommended_stage == "understand"
    assert view.results_by_stage["intake"][0].selection == "vigente"
    assert view.results_by_stage["intake"][0].validity == "valido"


def test_inspect_recommends_intake_on_empty_state(core: Core) -> None:
    core.initialize()
    view = core.inspect()
    assert view.next_recommended_stage == "intake"
    assert view.current_path == ()


def test_inspect_allows_resuming_without_loading_full_history_semantically(core: Core) -> None:
    core.initialize()
    _close_stage(core, "intake")
    _close_stage(core, "understand")
    _close_stage(core, "observe")

    view = core.inspect()
    assert view.next_recommended_stage == "features"
    assert len(view.current_path) == 3


def test_selection_is_derived_not_stored_as_flag(core: Core) -> None:
    core.initialize()
    seq = core.journal.last_seq()
    r1 = core.record_result(stage="intake", content={"conclusion": "draft"}, expected_last_seq=seq)

    # before any decision: selection is en_exploracion, purely derived
    view = core.inspect()
    assert view.results_by_stage["intake"][0].selection == "en_exploracion"

    # nothing in the raw journal entry itself stores a "selection" field
    raw_entries = core.journal.read_all()
    result_entry = next(e for e in raw_entries if e.kind == "result_recorded")
    assert "selection" not in result_entry.payload["header"]
    assert "selection" not in result_entry.payload["content"]
    assert "validity" not in result_entry.payload["header"]


def test_full_six_stage_walk_ends_with_model_selected(core: Core) -> None:
    core.initialize()
    for stage in ["intake", "understand", "observe", "features", "dataset"]:
        _close_stage(core, stage, decision="aceptar")
    _close_stage(core, "model", decision="seleccionar")

    view = core.inspect()
    assert view.next_recommended_stage is None
    assert len(view.current_path) == 6
    assert view.results_by_stage["model"][0].selection == "vigente"
