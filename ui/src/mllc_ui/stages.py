"""What the panel needs to know about the seven stages, read off the core's view."""

from __future__ import annotations

from mllc_core.operations import InspectView
from mllc_core.schema import STAGES


def is_stage(name: str) -> bool:
    """Whether ``name`` is one of the seven stages."""
    return name in STAGES


def stage_of_results(view: InspectView) -> dict[str, str]:
    """The stage of every result id in the view."""
    return {r.result_id: r.stage for results in view.results_by_stage.values() for r in results}
