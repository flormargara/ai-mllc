"""Golden rule evaluation: catalog lookup, verifier contract, and effect.

A verifier (a check, an attestation, or a discussion) never carries its
own force: the core resolves the effective force from the catalog by
rule id and version, records the evaluation, and applies its effect. Only
an active rule whose effective force is "bloqueante" and whose outcome is
"no_cumple" blocks a stage from closing — reusing the exact same
"requiere_revision" mechanism review propagation already relies on, not a
second state machine.
"""

from __future__ import annotations

import pytest

from mllc_core.errors import ConflictError, ValidationError
from mllc_core.golden_rules import GoldenRule, GoldenRuleCatalog
from mllc_core.operations import Core


def _record(core: Core, stage: str) -> str:
    seq = core.journal.last_seq()
    result = core.record_result(
        stage=stage,
        content={"conclusion": f"{stage} draft"},
        expected_last_seq=seq,
    )
    return result["result_id"]


def _decide(core: Core, result_id: str, decision: str = "aceptar") -> dict:
    seq = core.journal.last_seq()
    return core.decide(
        result_id=result_id,
        decision=decision,
        decided_by="data_scientist",
        expected_last_seq=seq,
    )


def _validity_of(core: Core, result_id: str) -> str:
    for results in core.inspect().results_by_stage.values():
        for r in results:
            if r.result_id == result_id:
                return r.validity
    raise KeyError(result_id)


def _catalog(*rules: GoldenRule) -> GoldenRuleCatalog:
    return GoldenRuleCatalog(rules=rules)


def _core_with_catalog(tmp_path, catalog: GoldenRuleCatalog) -> Core:
    return Core(tmp_path / ".mllc", catalog=catalog)


# ---------------------------------------------------------------------------
# Deterministic check
# ---------------------------------------------------------------------------
def test_deterministic_check_cumple_is_recorded_and_does_not_block(tmp_path) -> None:
    catalog = _catalog(
        GoldenRule(
            id="no-target-leakage",
            version=1,
            default_force="bloqueante",
            applicability={"stage": "observe"},
            mechanism="check_determinista",
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    r0 = _record(core, "intake")
    _decide(core, r0)
    r1 = _record(core, "understand")
    _decide(core, r1)
    r2 = _record(core, "observe")

    seq = core.journal.last_seq()
    outcome = core.evaluate_golden_rule(
        result_id=r2,
        rule_id="no-target-leakage",
        rule_version=1,
        mechanism="check_determinista",
        applicability={"stage": "observe"},
        outcome="cumple",
        evidence="no leaking columns found",
        expected_last_seq=seq,
    )

    assert outcome["created"] is True
    assert outcome["effective_force"] == "bloqueante"
    assert outcome["outcome"] == "cumple"
    assert _validity_of(core, r2) == "valido"
    # A satisfied blocking rule does not stop the stage from closing.
    result = _decide(core, r2)
    assert result["recorded"] is True


# ---------------------------------------------------------------------------
# Attestation / discussion mechanisms
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("mechanism", ["atestacion", "discusion"])
def test_attestation_and_discussion_mechanisms_are_recorded(tmp_path, mechanism) -> None:
    catalog = _catalog(
        GoldenRule(
            id="source-supports-target",
            version=2,
            default_force="alerta",
            applicability={"stage": "understand"},
            mechanism=mechanism,
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    r0 = _record(core, "intake")
    _decide(core, r0)
    r1 = _record(core, "understand")

    seq = core.journal.last_seq()
    outcome = core.evaluate_golden_rule(
        result_id=r1,
        rule_id="source-supports-target",
        rule_version=2,
        mechanism=mechanism,
        applicability={"stage": "understand"},
        outcome="no_cumple",
        evidence=["reviewed source lineage", "flagged a weak join key"],
        expected_last_seq=seq,
    )

    assert outcome["effective_force"] == "alerta"
    assert outcome["outcome"] == "no_cumple"
    # Alerta never blocks, regardless of outcome.
    assert _decide(core, r1)["recorded"] is True


# ---------------------------------------------------------------------------
# Invalid verifier output
# ---------------------------------------------------------------------------
def test_invalid_outcome_value_is_rejected_without_mutating_journal(tmp_path) -> None:
    catalog = _catalog(
        GoldenRule(
            id="rule-x",
            version=1,
            default_force="alerta",
            applicability={"stage": "intake"},
            mechanism="check_determinista",
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    r0 = _record(core, "intake")
    seq_before = core.journal.last_seq()

    with pytest.raises(ValidationError):
        core.evaluate_golden_rule(
            result_id=r0,
            rule_id="rule-x",
            rule_version=1,
            mechanism="check_determinista",
            applicability={"stage": "intake"},
            outcome="not-a-real-outcome",
            expected_last_seq=seq_before,
        )
    assert core.journal.last_seq() == seq_before


def test_missing_mechanism_is_rejected_without_mutating_journal(tmp_path) -> None:
    catalog = _catalog(
        GoldenRule(
            id="rule-x",
            version=1,
            default_force="alerta",
            applicability={"stage": "intake"},
            mechanism="check_determinista",
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    r0 = _record(core, "intake")
    seq_before = core.journal.last_seq()

    with pytest.raises(ValidationError):
        core.evaluate_golden_rule(
            result_id=r0,
            rule_id="rule-x",
            rule_version=1,
            mechanism="not-a-real-mechanism",
            applicability={"stage": "intake"},
            outcome="cumple",
            expected_last_seq=seq_before,
        )
    assert core.journal.last_seq() == seq_before


def test_malformed_evidence_shape_is_rejected_without_mutating_journal(tmp_path) -> None:
    catalog = _catalog(
        GoldenRule(
            id="rule-x",
            version=1,
            default_force="alerta",
            applicability={"stage": "intake"},
            mechanism="check_determinista",
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    r0 = _record(core, "intake")
    seq_before = core.journal.last_seq()

    with pytest.raises(ValidationError):
        core.evaluate_golden_rule(
            result_id=r0,
            rule_id="rule-x",
            rule_version=1,
            mechanism="check_determinista",
            applicability={"stage": "intake"},
            outcome="cumple",
            evidence=123,  # not a string or list of strings
            expected_last_seq=seq_before,
        )
    assert core.journal.last_seq() == seq_before


def test_verifier_failure_is_normalized_to_evidencia_insuficiente(tmp_path) -> None:
    # A verifier that could not run reports evidencia_insuficiente itself;
    # the core does not invent this outcome, it only accepts and records
    # what the verifier reports and never treats a raised exception from
    # the verifier tool as a silent pass.
    catalog = _catalog(
        GoldenRule(
            id="rule-x",
            version=1,
            default_force="bloqueante",
            applicability={"stage": "intake"},
            mechanism="check_determinista",
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    r0 = _record(core, "intake")
    seq = core.journal.last_seq()

    outcome = core.evaluate_golden_rule(
        result_id=r0,
        rule_id="rule-x",
        rule_version=1,
        mechanism="check_determinista",
        applicability={"stage": "intake"},
        outcome="evidencia_insuficiente",
        expected_last_seq=seq,
    )
    assert outcome["outcome"] == "evidencia_insuficiente"
    # Insufficient evidence on a blocking rule blocks exactly like no_cumple.
    with pytest.raises(ConflictError):
        _decide(core, r0)


# ---------------------------------------------------------------------------
# Draft rules never enforce, even if outcome is no_cumple.
# ---------------------------------------------------------------------------
def test_draft_rule_never_blocks_even_with_bloqueante_default_and_no_cumple(tmp_path) -> None:
    catalog = _catalog(
        GoldenRule(
            id="rule-draft",
            version=1,
            default_force="bloqueante",
            applicability={"stage": "intake"},
            mechanism="check_determinista",
            status="draft",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    r0 = _record(core, "intake")
    seq = core.journal.last_seq()

    outcome = core.evaluate_golden_rule(
        result_id=r0,
        rule_id="rule-draft",
        rule_version=1,
        mechanism="check_determinista",
        applicability={"stage": "intake"},
        outcome="no_cumple",
        expected_last_seq=seq,
    )
    assert outcome["effective_force"] == "sugerencia"
    assert _validity_of(core, r0) == "valido"
    assert _decide(core, r0)["recorded"] is True


# ---------------------------------------------------------------------------
# A verifier cannot invent or escalate/de-escalate a force, in either
# direction: the catalog is the sole source of truth for force.
# ---------------------------------------------------------------------------
def test_verifier_cannot_escalate_a_suggestion_to_blocking(tmp_path) -> None:
    catalog = _catalog(
        GoldenRule(
            id="rule-suggestion",
            version=1,
            default_force="sugerencia",
            applicability={"stage": "intake"},
            mechanism="check_determinista",
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    r0 = _record(core, "intake")
    seq = core.journal.last_seq()

    with pytest.raises(ValidationError):
        core.evaluate_golden_rule(
            result_id=r0,
            rule_id="rule-suggestion",
            rule_version=1,
            mechanism="check_determinista",
            applicability={"stage": "intake"},
            outcome="no_cumple",
            force="bloqueante",  # attempted escalation
            expected_last_seq=seq,
        )
    assert core.journal.last_seq() == seq


def test_verifier_cannot_deescalate_a_blocking_rule_to_suggestion(tmp_path) -> None:
    catalog = _catalog(
        GoldenRule(
            id="rule-blocking",
            version=1,
            default_force="bloqueante",
            applicability={"stage": "intake"},
            mechanism="check_determinista",
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    r0 = _record(core, "intake")
    seq = core.journal.last_seq()

    with pytest.raises(ValidationError):
        core.evaluate_golden_rule(
            result_id=r0,
            rule_id="rule-blocking",
            rule_version=1,
            mechanism="check_determinista",
            applicability={"stage": "intake"},
            outcome="no_cumple",
            force="sugerencia",  # attempted de-escalation
            expected_last_seq=seq,
        )
    assert core.journal.last_seq() == seq

    # Without the smuggled field, the catalog's own force is what applies
    # and still blocks.
    outcome = core.evaluate_golden_rule(
        result_id=r0,
        rule_id="rule-blocking",
        rule_version=1,
        mechanism="check_determinista",
        applicability={"stage": "intake"},
        outcome="no_cumple",
        expected_last_seq=seq,
    )
    assert outcome["effective_force"] == "bloqueante"
    with pytest.raises(ConflictError):
        _decide(core, r0)


# ---------------------------------------------------------------------------
# End-to-end blocking vs. non-blocking effects, reusing decide's existing
# requiere_revision gate rather than a parallel mechanism.
# ---------------------------------------------------------------------------
def test_blocking_force_with_no_cumple_prevents_closing_the_stage(tmp_path) -> None:
    catalog = _catalog(
        GoldenRule(
            id="integrity-gate",
            version=1,
            default_force="bloqueante",
            applicability={"stage": "dataset"},
            mechanism="check_determinista",
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    prev = None
    for stage in ("intake", "understand", "observe", "features"):
        rid = _record(core, stage)
        _decide(core, rid)
        prev = rid
    r_dataset = _record(core, "dataset")

    seq = core.journal.last_seq()
    core.evaluate_golden_rule(
        result_id=r_dataset,
        rule_id="integrity-gate",
        rule_version=1,
        mechanism="check_determinista",
        applicability={"stage": "dataset"},
        outcome="no_cumple",
        evidence="grain is not unique per key",
        expected_last_seq=seq,
    )

    assert _validity_of(core, r_dataset) == "requiere_revision"
    seq_before = core.journal.last_seq()
    with pytest.raises(ConflictError):
        _decide(core, r_dataset)
    assert core.journal.last_seq() == seq_before
    # Surfaced as a blocker, same as any other requiere_revision result.
    assert r_dataset in core.inspect().blockers


@pytest.mark.parametrize("force", ["alerta", "sugerencia"])
def test_non_blocking_force_with_no_cumple_still_allows_closing(tmp_path, force) -> None:
    catalog = _catalog(
        GoldenRule(
            id="soft-rule",
            version=1,
            default_force=force,
            applicability={"stage": "intake"},
            mechanism="check_determinista",
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    r0 = _record(core, "intake")

    seq = core.journal.last_seq()
    core.evaluate_golden_rule(
        result_id=r0,
        rule_id="soft-rule",
        rule_version=1,
        mechanism="check_determinista",
        applicability={"stage": "intake"},
        outcome="no_cumple",
        expected_last_seq=seq,
    )

    assert _validity_of(core, r0) == "valido"
    assert _decide(core, r0)["recorded"] is True


def test_no_aplica_outcome_never_blocks_regardless_of_force(tmp_path) -> None:
    catalog = _catalog(
        GoldenRule(
            id="conditional-rule",
            version=1,
            default_force="bloqueante",
            applicability={"stage": "intake"},
            mechanism="check_determinista",
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    r0 = _record(core, "intake")

    seq = core.journal.last_seq()
    core.evaluate_golden_rule(
        result_id=r0,
        rule_id="conditional-rule",
        rule_version=1,
        mechanism="check_determinista",
        applicability={"stage": "intake"},
        outcome="no_aplica",
        expected_last_seq=seq,
    )

    assert _validity_of(core, r0) == "valido"
    assert _decide(core, r0)["recorded"] is True


# ---------------------------------------------------------------------------
# Rule/result identity failures.
# ---------------------------------------------------------------------------
def test_evaluating_against_a_result_never_recorded_is_a_conflict(tmp_path) -> None:
    catalog = _catalog(
        GoldenRule(
            id="rule-x",
            version=1,
            default_force="alerta",
            applicability={"stage": "intake"},
            mechanism="check_determinista",
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    seq = core.journal.last_seq()

    with pytest.raises(ConflictError):
        core.evaluate_golden_rule(
            result_id="result_ghost",
            rule_id="rule-x",
            rule_version=1,
            mechanism="check_determinista",
            applicability={"stage": "intake"},
            outcome="cumple",
            expected_last_seq=seq,
        )
    assert core.journal.last_seq() == seq


def test_unknown_rule_id_or_version_is_not_found(tmp_path) -> None:
    core = _core_with_catalog(tmp_path, _catalog())
    core.initialize()
    r0 = _record(core, "intake")
    seq = core.journal.last_seq()

    from mllc_core.errors import NotFoundError

    with pytest.raises(NotFoundError):
        core.evaluate_golden_rule(
            result_id=r0,
            rule_id="does-not-exist",
            rule_version=1,
            mechanism="check_determinista",
            applicability={"stage": "intake"},
            outcome="cumple",
            expected_last_seq=seq,
        )
    assert core.journal.last_seq() == seq


# ---------------------------------------------------------------------------
# Idempotency and stale-seq, mirroring record_result/decide exactly.
# ---------------------------------------------------------------------------
def test_idempotency_key_prevents_duplicate_evaluation(tmp_path) -> None:
    catalog = _catalog(
        GoldenRule(
            id="rule-x",
            version=1,
            default_force="alerta",
            applicability={"stage": "intake"},
            mechanism="check_determinista",
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    r0 = _record(core, "intake")

    seq = core.journal.last_seq()
    first = core.evaluate_golden_rule(
        result_id=r0,
        rule_id="rule-x",
        rule_version=1,
        mechanism="check_determinista",
        applicability={"stage": "intake"},
        outcome="cumple",
        expected_last_seq=seq,
        idempotency_key="eval-1",
    )
    assert first["created"] is True
    seq_after_first = core.journal.last_seq()

    second = core.evaluate_golden_rule(
        result_id=r0,
        rule_id="rule-x",
        rule_version=1,
        mechanism="check_determinista",
        applicability={"stage": "intake"},
        outcome="cumple",
        expected_last_seq=seq_after_first,
        idempotency_key="eval-1",
    )
    assert second["created"] is False
    assert core.journal.last_seq() == seq_after_first


def test_stale_expected_last_seq_is_rejected_without_mutating_journal(tmp_path) -> None:
    catalog = _catalog(
        GoldenRule(
            id="rule-x",
            version=1,
            default_force="alerta",
            applicability={"stage": "intake"},
            mechanism="check_determinista",
            status="active",
        )
    )
    core = _core_with_catalog(tmp_path, catalog)
    core.initialize()
    r0 = _record(core, "intake")
    seq_before = core.journal.last_seq()

    with pytest.raises(ConflictError):
        core.evaluate_golden_rule(
            result_id=r0,
            rule_id="rule-x",
            rule_version=1,
            mechanism="check_determinista",
            applicability={"stage": "intake"},
            outcome="cumple",
            expected_last_seq=seq_before + 5,
        )
    assert core.journal.last_seq() == seq_before
