"""The optional deployment stage: prerequisite, two-part attestation close,
and the router that recommends it without pushing.

Deployment is the seventh stage: optional and downstream of a model closed
with a definitive evaluated solution. The core reuses the existing
selection states — `aceptado` for an accepted plan, `vigente` for an
attested deployment — and introduces no stage-specific state. These tests
pin the behavior the contract rests on.
"""

from __future__ import annotations

import pytest

from mllc_core.errors import ConflictError
from mllc_core.operations import Core

_OBLIGATORY = ("intake", "understand", "observe", "features", "dataset")


def _close(core: Core, stage: str, decision: str, depends_on: tuple[str, ...] = ()) -> str:
    """Record a result for ``stage`` and attribute ``decision`` to it."""
    seq = core.journal.last_seq()
    result = core.record_result(
        stage=stage,
        content={"conclusion": stage},
        depends_on=depends_on,
        expected_last_seq=seq,
    )
    seq = core.journal.last_seq()
    core.decide(
        result_id=result["result_id"],
        decision=decision,
        decided_by="data_scientist",
        expected_last_seq=seq,
    )
    return result["result_id"]


def _walk_to_selected_model(core: Core) -> str:
    """Drive intake→model to a model closed with `seleccionar`. Returns the
    model result id (now the current solution)."""
    core.initialize()
    for stage in _OBLIGATORY:
        _close(core, stage, "aceptar")
    return _close(core, "model", "seleccionar")


def _record(core: Core, stage: str, depends_on: tuple[str, ...] = ()) -> str:
    seq = core.journal.last_seq()
    result = core.record_result(
        stage=stage,
        content={"conclusion": stage},
        depends_on=depends_on,
        expected_last_seq=seq,
    )
    return result["result_id"]


def _decide(core: Core, result_id: str, decision: str) -> dict:
    seq = core.journal.last_seq()
    return core.decide(
        result_id=result_id,
        decision=decision,
        decided_by="data_scientist",
        expected_last_seq=seq,
    )


def _selection(core: Core, result_id: str) -> str | None:
    view = core.inspect()
    for results in view.results_by_stage.values():
        for r in results:
            if r.result_id == result_id:
                return r.selection
    return None


# ---------------------------------------------------------------------------
# Prerequisite: a mandatory model handoff
# ---------------------------------------------------------------------------
def test_deploy_requires_a_current_model(core: Core) -> None:
    core.initialize()
    for stage in _OBLIGATORY:
        _close(core, stage, "aceptar")
    # The model is recorded but not yet selected, so it is not current.
    _record(core, "model")
    seq = core.journal.last_seq()
    with pytest.raises(ConflictError):
        core.record_result(stage="deploy", content={"conclusion": "d"}, expected_last_seq=seq)


def test_deploy_is_reachable_once_a_model_is_selected(core: Core) -> None:
    model_id = _walk_to_selected_model(core)
    deploy_id = _record(core, "deploy", depends_on=(model_id,))
    assert deploy_id  # recording was accepted now that the model is current


def test_model_closed_without_a_solution_does_not_enable_deploy(core: Core) -> None:
    # A no-solution / inconclusive close is recorded as `descartar`, which
    # produces no current model and therefore no handoff: deploy stays shut.
    core.initialize()
    for stage in _OBLIGATORY:
        _close(core, stage, "aceptar")
    _close(core, "model", "descartar")
    seq = core.journal.last_seq()
    with pytest.raises(ConflictError):
        core.record_result(stage="deploy", content={"conclusion": "d"}, expected_last_seq=seq)


# ---------------------------------------------------------------------------
# Two-part close by attestation, reusing aceptado / vigente
# ---------------------------------------------------------------------------
def test_accepting_the_plan_leaves_deploy_accepted_not_current(core: Core) -> None:
    model_id = _walk_to_selected_model(core)
    deploy_id = _record(core, "deploy", depends_on=(model_id,))
    _decide(core, deploy_id, "aceptar")
    # Acceptance alone is the first part of the close: the plan is accepted,
    # but the deployment is not yet confirmed, so it is not current.
    assert _selection(core, deploy_id) == "aceptado"


def test_attestation_promotes_an_accepted_deploy_to_current(core: Core) -> None:
    model_id = _walk_to_selected_model(core)
    deploy_id = _record(core, "deploy", depends_on=(model_id,))
    _decide(core, deploy_id, "aceptar")
    _decide(core, deploy_id, "atestar")
    assert _selection(core, deploy_id) == "vigente"


def test_attestation_before_acceptance_is_rejected(core: Core) -> None:
    model_id = _walk_to_selected_model(core)
    deploy_id = _record(core, "deploy", depends_on=(model_id,))
    with pytest.raises(ConflictError):
        _decide(core, deploy_id, "atestar")


def test_only_a_deploy_result_may_be_attested(core: Core) -> None:
    model_id = _walk_to_selected_model(core)
    # The selected model result is current and closed, but attestation is a
    # deployment-only mechanism; attesting it is rejected.
    with pytest.raises(ConflictError):
        _decide(core, model_id, "atestar")


def test_attestation_is_idempotent(core: Core) -> None:
    model_id = _walk_to_selected_model(core)
    deploy_id = _record(core, "deploy", depends_on=(model_id,))
    _decide(core, deploy_id, "aceptar")
    _decide(core, deploy_id, "atestar")
    repeat = _decide(core, deploy_id, "atestar")
    assert repeat["recorded"] is False
    assert _selection(core, deploy_id) == "vigente"


def test_redeploy_is_a_new_revision_that_supersedes_the_prior(core: Core) -> None:
    model_id = _walk_to_selected_model(core)
    first = _record(core, "deploy", depends_on=(model_id,))
    _decide(core, first, "aceptar")
    _decide(core, first, "atestar")
    assert _selection(core, first) == "vigente"

    # A redeploy is a brand-new deployment result, accepted and attested.
    second = _record(core, "deploy", depends_on=(model_id,))
    _decide(core, second, "aceptar")
    _decide(core, second, "atestar")
    assert _selection(core, second) == "vigente"
    assert _selection(core, first) == "sustituido"


# ---------------------------------------------------------------------------
# Router: recommend deploy as optional, never push, and keep model's close
# ---------------------------------------------------------------------------
def test_router_treats_a_selected_model_as_a_complete_walk(core: Core) -> None:
    _walk_to_selected_model(core)
    view = core.inspect()
    # The obligatory core is complete: nothing is pushed next...
    assert view.next_recommended_stage is None
    # ...but deployment is offered as an optional continuation.
    assert view.optional_next_stage == "deploy"


def test_router_stops_offering_deploy_once_it_is_current(core: Core) -> None:
    model_id = _walk_to_selected_model(core)
    deploy_id = _record(core, "deploy", depends_on=(model_id,))
    _decide(core, deploy_id, "aceptar")
    _decide(core, deploy_id, "atestar")
    view = core.inspect()
    assert view.next_recommended_stage is None
    assert view.optional_next_stage is None


def test_router_keeps_offering_deploy_while_only_accepted(core: Core) -> None:
    model_id = _walk_to_selected_model(core)
    deploy_id = _record(core, "deploy", depends_on=(model_id,))
    _decide(core, deploy_id, "aceptar")
    view = core.inspect()
    # Accepted but not attested: deployment is still the optional next step
    # (the attestation is still owed), and nothing is pushed.
    assert view.next_recommended_stage is None
    assert view.optional_next_stage == "deploy"


def test_no_optional_stage_before_the_model_is_selected(core: Core) -> None:
    core.initialize()
    for stage in _OBLIGATORY:
        _close(core, stage, "aceptar")
    _record(core, "model")  # recorded, not selected
    view = core.inspect()
    assert view.next_recommended_stage == "model"
    assert view.optional_next_stage is None


# ---------------------------------------------------------------------------
# Returning from deployment never reopens the model close
# ---------------------------------------------------------------------------
def test_returning_to_model_after_deploy_marks_deploy_for_review(core: Core) -> None:
    model_id = _walk_to_selected_model(core)
    deploy_id = _record(core, "deploy", depends_on=(model_id,))
    _decide(core, deploy_id, "aceptar")
    _decide(core, deploy_id, "atestar")
    assert _selection(core, deploy_id) == "vigente"

    # The Data Scientist returns to Modeling and selects a new solution: a
    # new revision, which supersedes the old model and leaves the deployment
    # built on it needing review — without deleting history.
    new_model = _record(core, "model", depends_on=())
    _decide(core, new_model, "seleccionar")
    assert _selection(core, new_model) == "vigente"
    assert _selection(core, model_id) == "sustituido"
    # The deployment that depended on the old model is now awaiting review,
    # so it is no longer the current deployment.
    assert _selection(core, deploy_id) == "aceptado"
    assert deploy_id in core.inspect().blockers
    # The router re-offers deployment as the optional next step.
    assert core.inspect().optional_next_stage == "deploy"


def test_revalidating_a_returned_deploy_requires_fresh_attestation(core: Core) -> None:
    # A deployment is attested against a specific model. When the model is
    # superseded, clearing the review mark alone must not restore the stale
    # attestation: the deployment stays `aceptado` until it is attested again
    # against the new model.
    model_id = _walk_to_selected_model(core)
    deploy_id = _record(core, "deploy", depends_on=(model_id,))
    _decide(core, deploy_id, "aceptar")
    _decide(core, deploy_id, "atestar")

    new_model = _record(core, "model")
    _decide(core, new_model, "seleccionar")
    assert _selection(core, deploy_id) == "aceptado"

    # Revalidate the deployment against the new model: the review mark lifts,
    # but the deployment is still only accepted, not current.
    _decide(core, deploy_id, "revalidar")
    assert _selection(core, deploy_id) == "aceptado"

    # Only a fresh attestation returns it to current.
    _decide(core, deploy_id, "atestar")
    assert _selection(core, deploy_id) == "vigente"


def test_conditional_acceptance_also_opens_the_two_part_close(core: Core) -> None:
    # The plan may be accepted conditionally; it is still only the first part
    # of the close, so the result is `aceptado` until it is attested.
    model_id = _walk_to_selected_model(core)
    deploy_id = _record(core, "deploy", depends_on=(model_id,))
    _decide(core, deploy_id, "aceptar-condicionalmente")
    assert _selection(core, deploy_id) == "aceptado"
    _decide(core, deploy_id, "atestar")
    assert _selection(core, deploy_id) == "vigente"
