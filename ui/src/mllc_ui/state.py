"""The state the page shows, read through the core and nothing else.

Everything here is derived from ``Core.inspect()``; the panel adds only a
presentation summary per stage (which label the sidebar paints), never its own
derivation of selection, validity, path or blockers.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mllc_core.errors import NotFoundError
from mllc_core.operations import Core, InspectView
from mllc_core.schema import (
    SELECTION_ACEPTADO,
    SELECTION_EN_EXPLORACION,
    SELECTION_VIGENTE,
    STAGES,
    VALIDITY_REQUIERE_REVISION,
)

from mllc_ui.live_fingerprint import fingerprint
from mllc_ui.stages import stage_of_results

# Presentation statuses of one stage in the sidebar, in precedence order:
#   needs_review  a result on the table was left needing review
#   current       the stage has the current result and is on the current path
#   exploring     a result is under exploration or accepted, not yet current
#   off_path      the stage has a current result but the path stops before it
#   pending       nothing live in this stage yet
STATUS_NEEDS_REVIEW = "needs_review"
STATUS_CURRENT = "current"
STATUS_EXPLORING = "exploring"
STATUS_OFF_PATH = "off_path"
STATUS_PENDING = "pending"


def _stage_status(view: InspectView, stage: str) -> tuple[str, str | None]:
    results = view.results_by_stage.get(stage, ())
    on_path = [r for r in results if r.result_id in view.current_path]
    if any(r.validity == VALIDITY_REQUIERE_REVISION and r.result_id in view.blockers for r in results):
        return STATUS_NEEDS_REVIEW, on_path[0].result_id if on_path else None
    if on_path:
        return STATUS_CURRENT, on_path[0].result_id
    if any(r.selection in (SELECTION_EN_EXPLORACION, SELECTION_ACEPTADO) for r in results):
        return STATUS_EXPLORING, None
    if any(r.selection == SELECTION_VIGENTE for r in results):
        return STATUS_OFF_PATH, None
    return STATUS_PENDING, None


def _stage_on_path(view: InspectView, stage: str) -> bool:
    return any(r.result_id in view.current_path for r in view.results_by_stage.get(stage, ()))


def _stage_summary(view: InspectView, stage: str) -> dict[str, Any]:
    status, current_result_id = _stage_status(view, stage)
    return {
        "stage": stage,
        "status": status,
        "on_path": _stage_on_path(view, stage),
        "is_next": view.next_recommended_stage == stage,
        "is_optional_next": view.optional_next_stage == stage,
        "result_count": len(view.results_by_stage.get(stage, ())),
        "current_result_id": current_result_id,
    }


def _blockers(view: InspectView) -> list[dict[str, str]]:
    stage_of = stage_of_results(view)
    return [{"result_id": rid, "stage": stage_of[rid]} for rid in view.blockers]


def build_state(mllc_root: Path | str) -> dict[str, Any]:
    """The payload of the state endpoint for the ``.mllc/`` root.

    ``{"status": "empty"}`` when the root holds no initiative. Any other
    failure propagates to the server, which reports it without a traceback.
    """
    root = Path(mllc_root)
    token = fingerprint(root)  # before inspect: a racing write only causes a refetch
    try:
        view = Core(root).inspect()
    except NotFoundError:
        return {"status": "empty", "fingerprint": token, "last_seq": 0}
    return {
        "status": "ok",
        "fingerprint": token,
        "initiative_id": view.initiative_id,
        "created_at": view.created_at,
        "last_seq": view.last_seq,
        "stages": [_stage_summary(view, stage) for stage in STAGES],
        "current_path": list(view.current_path),
        "next_recommended_stage": view.next_recommended_stage,
        "optional_next_stage": view.optional_next_stage,
        "blockers": _blockers(view),
    }
