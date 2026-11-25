"""The common result envelope: a structured, versioned frontier the core
validates and registers, without turning each stage's scientific payload
into a rigid field-by-field schema.

Every recognized envelope field is optional — a stage never invents a
field (or an artifact) only to satisfy the contract. When a field is
present it must have the right shape. Any other key in ``content`` is the
stage's opaque payload: the core carries it verbatim and never validates
it.
"""

import pytest

from mllc_core.errors import ValidationError
from mllc_core.operations import Core


def _init_and_seq(core: Core) -> int:
    core.initialize()
    return core.journal.last_seq()


def test_record_result_accepts_a_full_envelope(core: Core) -> None:
    seq = _init_and_seq(core)
    result = core.record_result(
        stage="intake",
        content={
            "conclusion": "The initiative is feasible with the named data.",
            "interpretation": "Signals cover the target window.",
            "recommendation": "Proceed to understand the sources.",
            "evidence": ["source A has 2y history", "target base rate ~4%"],
            "assumptions": ["labels are trustworthy"],
            "limitations": ["one source lacks a delay column"],
            "unknowns": ["exact refresh cadence of source B"],
            # opaque, stage-specific payload alongside the envelope:
            "objective": "predict next best product",
            "target_population": "active customers",
        },
        expected_last_seq=seq,
    )
    assert result["created"] is True


def test_record_result_accepts_an_empty_envelope(core: Core) -> None:
    # No field is mandatory: an empty content is a structurally valid
    # (if uninformative) envelope. This keeps the contract flexible and
    # is what lets predecessor/stale-seq conflicts surface on their own.
    seq = _init_and_seq(core)
    result = core.record_result(stage="intake", content={}, expected_last_seq=seq)
    assert result["created"] is True


def test_evidence_accepts_a_string_or_a_list(core: Core) -> None:
    seq = _init_and_seq(core)
    r1 = core.record_result(
        stage="intake", content={"evidence": "a prose summary"}, expected_last_seq=seq
    )
    assert r1["created"] is True


def test_rejects_non_string_conclusion(core: Core) -> None:
    seq = _init_and_seq(core)
    with pytest.raises(ValidationError):
        core.record_result(stage="intake", content={"conclusion": 123}, expected_last_seq=seq)


def test_rejects_non_list_limitations(core: Core) -> None:
    seq = _init_and_seq(core)
    with pytest.raises(ValidationError):
        core.record_result(
            stage="intake", content={"limitations": "should be a list"}, expected_last_seq=seq
        )


def test_rejects_list_field_with_a_non_string_member(core: Core) -> None:
    seq = _init_and_seq(core)
    with pytest.raises(ValidationError):
        core.record_result(
            stage="intake", content={"unknowns": ["ok", 3]}, expected_last_seq=seq
        )


def test_rejects_evidence_that_is_neither_string_nor_list(core: Core) -> None:
    seq = _init_and_seq(core)
    with pytest.raises(ValidationError):
        core.record_result(stage="intake", content={"evidence": 42}, expected_last_seq=seq)


def test_a_malformed_envelope_does_not_mutate_the_journal(core: Core) -> None:
    seq = _init_and_seq(core)
    with pytest.raises(ValidationError):
        core.record_result(
            stage="intake", content={"assumptions": "not a list"}, expected_last_seq=seq
        )
    # validation happens before any write: the journal is untouched.
    assert core.journal.last_seq() == seq


def test_inspect_projects_the_registered_envelope_apart_from_payload(core: Core) -> None:
    seq = _init_and_seq(core)
    core.record_result(
        stage="intake",
        content={
            "conclusion": "feasible",
            "limitations": ["one gap"],
            "objective": "opaque payload key",
        },
        expected_last_seq=seq,
    )
    view = core.inspect()
    intake = view.results_by_stage["intake"][0].to_dict()
    envelope = intake["envelope"]
    assert envelope["conclusion"] == "feasible"
    assert envelope["limitations"] == ["one gap"]
    # the opaque payload key is NOT part of the registered envelope frontier
    assert "objective" not in envelope
    # but it is preserved verbatim in content
    assert intake["content"]["objective"] == "opaque payload key"
