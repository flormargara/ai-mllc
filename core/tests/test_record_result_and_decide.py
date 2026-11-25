import pytest

from mllc_core.errors import ConflictError, ValidationError
from mllc_core.operations import Core


def _init_and_seq(core: Core) -> int:
    core.initialize()
    return core.journal.last_seq()


def test_record_result_requires_prior_stage_accepted(core: Core) -> None:
    seq = _init_and_seq(core)
    # intake has no predecessor: recording its result is allowed straight away
    result = core.record_result(
        stage="intake",
        content={"conclusion": "fixture"},
        expected_last_seq=seq,
    )
    assert result["created"] is True

    seq = core.journal.last_seq()
    with pytest.raises(ConflictError):
        # understand's predecessor (intake) has not been *decided* yet
        core.record_result(
            stage="understand",
            content={"conclusion": "fixture"},
            expected_last_seq=seq,
        )


def test_decide_before_record_result_is_rejected(core: Core) -> None:
    seq = _init_and_seq(core)
    with pytest.raises(ConflictError):
        core.decide(
            result_id="result_does_not_exist",
            decision="aceptar",
            decided_by="data_scientist",
            expected_last_seq=seq,
        )


def test_full_close_unblocks_next_stage(core: Core) -> None:
    seq = _init_and_seq(core)
    r1 = core.record_result(stage="intake", content={"conclusion": "fixture"}, expected_last_seq=seq)
    seq = core.journal.last_seq()
    core.decide(
        result_id=r1["result_id"],
        decision="aceptar",
        decided_by="data_scientist",
        expected_last_seq=seq,
    )
    seq = core.journal.last_seq()

    r2 = core.record_result(stage="understand", content={"conclusion": "fixture 2"}, expected_last_seq=seq)
    assert r2["created"] is True


def test_record_result_rejects_unknown_stage(core: Core) -> None:
    seq = _init_and_seq(core)
    with pytest.raises(ValidationError):
        core.record_result(stage="not_a_stage", content={}, expected_last_seq=seq)


def test_decide_rejects_unknown_decision_kind(core: Core) -> None:
    seq = _init_and_seq(core)
    r1 = core.record_result(stage="intake", content={"conclusion": "fixture"}, expected_last_seq=seq)
    seq = core.journal.last_seq()
    with pytest.raises(ValidationError):
        core.decide(
            result_id=r1["result_id"],
            decision="not_a_decision",
            decided_by="data_scientist",
            expected_last_seq=seq,
        )


def test_record_result_is_idempotent_by_key(core: Core) -> None:
    seq = _init_and_seq(core)
    r1 = core.record_result(
        stage="intake",
        content={"conclusion": "fixture"},
        expected_last_seq=seq,
        idempotency_key="intake-fixture-v1",
    )
    seq = core.journal.last_seq()
    r2 = core.record_result(
        stage="intake",
        content={"conclusion": "fixture"},
        expected_last_seq=seq,
        idempotency_key="intake-fixture-v1",
    )
    assert r2["created"] is False
    assert r2["result_id"] == r1["result_id"]
    assert core.journal.last_seq() == seq  # no new entry appended


def test_decide_is_idempotent_by_key(core: Core) -> None:
    seq = _init_and_seq(core)
    r1 = core.record_result(stage="intake", content={"conclusion": "fixture"}, expected_last_seq=seq)
    seq = core.journal.last_seq()
    core.decide(
        result_id=r1["result_id"],
        decision="aceptar",
        decided_by="data_scientist",
        expected_last_seq=seq,
        idempotency_key="close-intake-v1",
    )
    seq = core.journal.last_seq()
    result = core.decide(
        result_id=r1["result_id"],
        decision="aceptar",
        decided_by="data_scientist",
        expected_last_seq=seq,
        idempotency_key="close-intake-v1",
    )
    assert result["recorded"] is False
    assert core.journal.last_seq() == seq  # no new entry appended


def test_repeating_close_decision_without_key_does_not_duplicate(core: Core) -> None:
    """Repeating a public operation (accept the same result again) must
    not duplicate the initiative or result per the issue's mutation
    guarantee, even without an explicit idempotency key."""
    seq = _init_and_seq(core)
    r1 = core.record_result(stage="intake", content={"conclusion": "fixture"}, expected_last_seq=seq)
    seq = core.journal.last_seq()
    core.decide(result_id=r1["result_id"], decision="aceptar", decided_by="ds", expected_last_seq=seq)
    seq = core.journal.last_seq()
    result = core.decide(result_id=r1["result_id"], decision="aceptar", decided_by="ds", expected_last_seq=seq)
    assert result["recorded"] is False
    assert core.journal.last_seq() == seq
