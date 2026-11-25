"""The results of one stage, as the stage panel shows them.

Selection, validity and dependencies come from ``Core.inspect()``; the raw
journal adds what ``inspect`` does not carry: when each decision was taken and
the golden-rule evaluations recorded against each result. Nothing here
re-derives state. A rule evaluation is flagged ``blocking`` with the same
condition the core uses to mark a result for review (an effective force of
*bloqueante* and an outcome that blocks), so the page can tell a review mark
caused by a rule from one caused by a substitution upstream.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mllc_core.errors import NotFoundError
from mllc_core.golden_rules import BLOCKING_OUTCOME_KINDS, FORCE_BLOQUEANTE
from mllc_core.operations import Core, ResultView
from mllc_core.schema import (
    ENTRY_DECISION_RECORDED,
    ENTRY_RULE_EVALUATION_RECORDED,
    SELECTION_VIGENTE,
)

from mllc_ui.live_fingerprint import fingerprint
from mllc_ui.stages import stage_of_results


def _decision(entry_recorded_at: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "decision": payload.get("decision"),
        "decided_by": payload.get("decided_by"),
        "rationale": payload.get("rationale"),
        "recorded_at": entry_recorded_at,
    }


def _evaluation(entry_recorded_at: str, payload: dict[str, Any]) -> dict[str, Any]:
    force = payload.get("effective_force")
    outcome = payload.get("outcome")
    return {
        "evaluation_id": payload.get("evaluation_id"),
        "rule_id": payload.get("rule_id"),
        "rule_version": payload.get("rule_version"),
        "outcome": outcome,
        "effective_force": force,
        "blocking": force == FORCE_BLOQUEANTE and outcome in BLOCKING_OUTCOME_KINDS,
        "evidence": payload.get("evidence"),
        "recorded_at": entry_recorded_at,
    }


def _result(
    result: ResultView,
    stage_of: dict[str, str],
    decisions: list[dict[str, Any]],
    evaluations: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "result_id": result.result_id,
        "recorded_at": result.recorded_at,
        "selection": result.selection,
        "validity": result.validity,
        "depends_on": [
            {"result_id": rid, "stage": stage_of.get(rid)} for rid in result.depends_on
        ],
        "envelope": result.to_dict()["envelope"],
        "decisions": decisions,
        "rule_evaluations": evaluations,
    }


def build_stage(mllc_root: Path | str, stage: str) -> dict[str, Any]:
    """The payload of the stage endpoint for one of the seven stages.

    ``{"status": "empty"}`` when the root holds no initiative. The current
    result comes first; the others keep the order in which they were recorded.
    """
    root = Path(mllc_root)
    core = Core(root)
    token = fingerprint(root)  # before reading: a racing write only causes a refetch
    try:
        view = core.inspect()
    except NotFoundError:
        return {"status": "empty", "fingerprint": token}

    decisions: dict[str, list[dict[str, Any]]] = {}
    evaluations: dict[str, list[dict[str, Any]]] = {}
    for entry in core.journal.read_all():
        rid = entry.payload.get("result_id")
        if entry.kind == ENTRY_DECISION_RECORDED:
            decisions.setdefault(rid, []).append(_decision(entry.recorded_at, entry.payload))
        elif entry.kind == ENTRY_RULE_EVALUATION_RECORDED:
            evaluations.setdefault(rid, []).append(_evaluation(entry.recorded_at, entry.payload))

    stage_of = stage_of_results(view)
    results = [
        _result(r, stage_of, decisions.get(r.result_id, []), evaluations.get(r.result_id, []))
        for r in view.results_by_stage.get(stage, ())
    ]
    results.sort(key=lambda r: r["selection"] != SELECTION_VIGENTE)  # stable: vigente first
    return {"status": "ok", "fingerprint": token, "stage": stage, "results": results}
