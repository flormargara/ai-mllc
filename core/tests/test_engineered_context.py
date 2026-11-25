"""The engineered context the core composes for a stage's skill.

These tests hold ``compose_context`` to its contract: it projects the
compact view down to what a bound skill needs to start a stage — the
relevant current results, the upstream dependency, what is blocked, what
awaits a decision, and what needs review — and resolves the golden rules
for the stage with their effective force from the catalog. It never ships
the whole history or the opaque scientific payload, and it never carries a
journal path or propagation logic.
"""

from __future__ import annotations

import pytest

from mllc_core.context import AUTHORITY_ORDER
from mllc_core.errors import ValidationError
from mllc_core.golden_rules import GoldenRuleCatalog
from mllc_core.operations import Core
from mllc_core.schema import RESERVED_ENVELOPE_FIELDS


def _record_and_close(core: Core, stage: str, depends_on: tuple[str, ...] = ()) -> str:
    seq = core.journal.last_seq()
    rec = core.record_result(
        stage=stage,
        content={"conclusion": f"{stage} conclusion", "_payload": f"{stage} payload"},
        depends_on=depends_on,
        expected_last_seq=seq,
    )
    result_id = rec["result_id"]
    decision = "seleccionar" if stage == "model" else "aceptar"
    core.decide(
        result_id=result_id,
        decision=decision,
        decided_by="data_scientist",
        expected_last_seq=core.journal.last_seq(),
    )
    return result_id


def test_context_for_the_first_stage_has_no_upstream(core: Core) -> None:
    core.initialize()
    ctx = core.compose_context("intake")

    assert ctx.stage == "intake"
    assert ctx.upstream is None
    assert ctx.current_path == ()
    assert ctx.next_recommended_stage == "intake"
    assert ctx.authority_order == AUTHORITY_ORDER
    assert ctx.envelope_contract == RESERVED_ENVELOPE_FIELDS
    assert ctx.effective_golden_rules == ()


def test_unknown_stage_is_rejected(core: Core) -> None:
    core.initialize()
    with pytest.raises(ValidationError):
        core.compose_context("not-a-stage")


def test_context_carries_the_upstream_dependency_and_current_path(core: Core) -> None:
    core.initialize()
    intake_id = _record_and_close(core, "intake")

    ctx = core.compose_context("understand")

    # The upstream is intake's current result — the dependency this stage
    # declares — projected as a summary, not the raw journal entry.
    assert ctx.upstream is not None
    assert ctx.upstream["result_id"] == intake_id
    assert ctx.upstream["stage"] == "intake"
    assert ctx.upstream["selection"] == "vigente"
    # The current path is the spine of current results so far.
    assert [r["result_id"] for r in ctx.current_path] == [intake_id]


def test_context_ships_the_envelope_not_the_opaque_payload(core: Core) -> None:
    core.initialize()
    _record_and_close(core, "intake")

    ctx = core.compose_context("understand")

    # The recognized envelope rides along; the stage's opaque payload does
    # not — prior detail is recovered on demand through inspect, not pushed
    # into every invocation.
    assert ctx.upstream["envelope"] == {"conclusion": "intake conclusion"}
    assert "_payload" not in ctx.upstream["envelope"]


def test_context_surfaces_a_result_awaiting_a_decision(core: Core) -> None:
    core.initialize()
    seq = core.journal.last_seq()
    rec = core.record_result(
        stage="intake", content={"conclusion": "draft"}, expected_last_seq=seq
    )

    ctx = core.compose_context("intake")

    # Recorded but not closed: the Data Scientist still owes a decision.
    pending = [r["result_id"] for r in ctx.pending_decisions]
    assert rec["result_id"] in pending
    # It is not on the current path, because it is not yet current.
    assert ctx.current_path == ()


def test_context_surfaces_a_change_needing_review_as_a_blocker(core: Core) -> None:
    # A blocking golden rule that fails marks the target as requiring
    # review; the composed context surfaces it as both a blocker id and a
    # change needing review, so the skill can reason about the frontier.
    catalog = GoldenRuleCatalog.from_dicts(
        [
            {
                "id": "integrity-gate",
                "version": 1,
                "default_force": "bloqueante",
                "applicability": {"stage": "intake"},
                "mechanism": "check_determinista",
                "status": "active",
            }
        ]
    )
    core = Core(core.root, catalog=catalog)
    core.initialize()
    seq = core.journal.last_seq()
    rec = core.record_result(
        stage="intake", content={"conclusion": "x"}, expected_last_seq=seq
    )
    result_id = rec["result_id"]
    core.evaluate_golden_rule(
        result_id=result_id,
        rule_id="integrity-gate",
        rule_version=1,
        mechanism="check_determinista",
        outcome="no_cumple",
        applicability={"stage": "intake"},
        expected_last_seq=core.journal.last_seq(),
    )

    ctx = core.compose_context("intake")

    assert result_id in ctx.blockers
    review_ids = [r["result_id"] for r in ctx.changes_needing_review]
    assert result_id in review_ids
    # A change needing review is always still on the table: the set matches
    # the blockers, never a superseded or discarded result.
    assert set(review_ids) == set(ctx.blockers)


def test_effective_golden_rules_resolve_from_catalog_for_the_stage(core: Core) -> None:
    catalog = GoldenRuleCatalog.from_dicts(
        [
            {
                "id": "intake-rule",
                "version": 1,
                "default_force": "bloqueante",
                "applicability": {"stage": "intake"},
                "mechanism": "check_determinista",
                "status": "active",
            },
            {
                "id": "model-rule",
                "version": 1,
                "default_force": "alerta",
                "applicability": {"stage": "model"},
                "mechanism": "atestacion",
                "status": "active",
            },
            {
                "id": "draft-intake-rule",
                "version": 1,
                "default_force": "bloqueante",
                "applicability": {"stage": "intake"},
                "mechanism": "discusion",
                "status": "draft",
            },
            {
                "id": "global-rule",
                "version": 1,
                "default_force": "sugerencia",
                "applicability": {},
                "mechanism": "discusion",
                "status": "active",
            },
        ]
    )
    core = Core(core.root, catalog=catalog)
    core.initialize()

    rules = {r["rule_id"]: r for r in core.compose_context("intake").effective_golden_rules}

    # Only the intake rules and the global (no-stage) rule apply here.
    assert set(rules) == {"intake-rule", "draft-intake-rule", "global-rule"}
    assert "model-rule" not in rules
    # The active blocking rule keeps its force; the draft one resolves to a
    # suggestion, never presented as if it could block.
    assert rules["intake-rule"]["effective_force"] == "bloqueante"
    assert rules["draft-intake-rule"]["effective_force"] == "sugerencia"


def test_superseded_results_are_not_on_the_current_path(core: Core) -> None:
    core.initialize()
    # First accepted intake result.
    first = _record_and_close(core, "intake")
    # A second intake result, then accepted: it supersedes the first as the
    # current head.
    seq = core.journal.last_seq()
    second = core.record_result(
        stage="intake", content={"conclusion": "revision"}, expected_last_seq=seq
    )["result_id"]
    core.decide(
        result_id=second,
        decision="aceptar",
        decided_by="data_scientist",
        expected_last_seq=core.journal.last_seq(),
    )

    ctx = core.compose_context("understand")

    path_ids = [r["result_id"] for r in ctx.current_path]
    assert second in path_ids
    assert first not in path_ids  # the superseded result is not shipped on the path
