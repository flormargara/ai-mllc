"""What the stage endpoint tells the page about the results of one stage."""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path

import pytest
from mllc_core.golden_rules import GoldenRuleCatalog
from mllc_core.operations import Core

from conftest import _serve

serving = contextmanager(_serve)


def _stage(panel, stage: str) -> dict:
    return panel.get_json(f"/api/stage/{stage}")


def _by_selection(payload: dict) -> dict[str, dict]:
    return {r["selection"]: r for r in payload["results"]}


def test_a_stage_with_a_substitution_lists_the_current_and_the_superseded_result(demo_panel) -> None:
    payload = _stage(demo_panel, "dataset")
    assert payload["status"] == "ok"
    assert payload["stage"] == "dataset"
    by_selection = _by_selection(payload)
    assert set(by_selection) == {"vigente", "sustituido"}
    assert by_selection["vigente"]["envelope"]["conclusion"].startswith("Dataset corregido")
    assert by_selection["sustituido"]["envelope"]["conclusion"].startswith("Dataset de entrenamiento")


def test_the_current_result_comes_first(demo_panel) -> None:
    payload = _stage(demo_panel, "dataset")
    assert [r["selection"] for r in payload["results"]] == ["vigente", "sustituido"]


def test_results_carry_selection_and_validity_as_the_core_derives_them(demo_panel, demo_project) -> None:
    view = Core(demo_project / ".mllc").inspect()
    for stage in ("intake", "dataset", "model", "deploy"):
        served = {r["result_id"]: r for r in _stage(demo_panel, stage)["results"]}
        expected = {r.result_id: r for r in view.results_by_stage[stage]}
        assert set(served) == set(expected)
        for rid, result in expected.items():
            assert served[rid]["selection"] == result.selection
            assert served[rid]["validity"] == result.validity
            assert served[rid]["recorded_at"] == result.recorded_at


def test_a_result_names_the_results_it_depends_on_with_their_stage(demo_panel, demo_project) -> None:
    view = Core(demo_project / ".mllc").inspect()
    model = _stage(demo_panel, "model")["results"][0]
    dataset_v1 = next(r for r in view.results_by_stage["dataset"] if r.selection == "sustituido")
    assert model["depends_on"] == [{"result_id": dataset_v1.result_id, "stage": "dataset"}]
    assert _stage(demo_panel, "intake")["results"][0]["depends_on"] == []


def test_decisions_carry_kind_author_time_and_reason(demo_panel) -> None:
    (intake,) = _stage(demo_panel, "intake")["results"]
    (decision,) = intake["decisions"]
    assert decision["decision"] == "aceptar"
    assert decision["decided_by"] == "data_scientist"
    assert decision["rationale"].startswith("El alcance")
    assert decision["recorded_at"]


def test_a_decision_without_a_reason_is_served_as_such(demo_panel) -> None:
    (understand,) = _stage(demo_panel, "understand")["results"]
    (decision,) = understand["decisions"]
    assert decision["decision"] == "aceptar"
    assert not decision["rationale"]
    assert decision["recorded_at"]


def test_rule_evaluations_carry_rule_version_outcome_and_effective_force(demo_panel) -> None:
    (features,) = _stage(demo_panel, "features")["results"]
    rules = {e["rule_id"]: e for e in features["rule_evaluations"]}
    assert set(rules) == {"features-as-of-sin-leakage", "asociacion-anomala-dispara-probe"}
    blocking = rules["features-as-of-sin-leakage"]
    assert (blocking["rule_version"], blocking["outcome"], blocking["effective_force"]) == (1, "no_cumple", "bloqueante")
    assert blocking["blocking"] is True
    assert "dias_desde_ultima_factura" in blocking["evidence"]
    alert = rules["asociacion-anomala-dispara-probe"]
    assert (alert["effective_force"], alert["blocking"]) == ("alerta", False)


def test_a_review_mark_from_a_substitution_is_told_apart_from_a_blocking_rule(demo_panel) -> None:
    (features,) = _stage(demo_panel, "features")["results"]
    (model,) = _stage(demo_panel, "model")["results"]
    assert features["validity"] == model["validity"] == "requiere_revision"
    assert any(e["blocking"] for e in features["rule_evaluations"])
    assert model["rule_evaluations"] == []


def test_only_the_envelope_fields_that_are_present_are_served(demo_panel) -> None:
    (intake,) = _stage(demo_panel, "intake")["results"]
    assert set(intake["envelope"]) == {"conclusion", "assumptions"}


def test_a_stage_without_results_is_an_empty_list(tmp_path: Path) -> None:
    core = Core(tmp_path / "p" / ".mllc")
    core.initialize()
    with serving(tmp_path / "p" / ".mllc") as panel:
        payload = panel.get_json("/api/stage/model")
    assert payload["status"] == "ok"
    assert payload["results"] == []


def test_a_stage_endpoint_without_an_initiative_is_the_empty_state(empty_panel) -> None:
    status, _, body = empty_panel.get("/api/stage/intake")
    assert status == 200
    assert json.loads(body)["status"] == "empty"
    assert b"Traceback" not in body


@pytest.mark.parametrize("name", ["nope", "INTAKE", "intake/x", "..", "%2e%2e", "intake%00", ""])
def test_an_unknown_stage_is_not_found(demo_panel, name: str) -> None:
    status, _, body = demo_panel.get(f"/api/stage/{name}")
    assert status == 404
    assert json.loads(body)["status"] == "error"


def test_a_nearly_empty_envelope_and_odd_decisions_do_not_break_the_payload(tmp_path: Path) -> None:
    root = tmp_path / "p" / ".mllc"
    core = Core(root, catalog=GoldenRuleCatalog.empty())
    core.initialize()
    rid = core.record_result(stage="intake", content={}, expected_last_seq=core.journal.last_seq())["result_id"]
    core.decide(
        result_id=rid, decision="aceptar", decided_by="ds", rationale="   ",
        expected_last_seq=core.journal.last_seq(),
    )
    with serving(root) as panel:
        (result,) = panel.get_json("/api/stage/intake")["results"]
    assert result["envelope"] == {}
    assert result["decisions"][0]["rationale"] in (None, "", "   ")
    assert result["rule_evaluations"] == []
