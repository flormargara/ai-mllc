"""Direct tests for cumulative state and review propagation.

Selection (where a result sits in the choice at its decision point) is
kept separate from validity (whether it may currently be trusted). A new
current result supersedes the previous one instead of deleting it, and
everything that depended on the superseded result — directly or
transitively — is marked as needing review until the Data Scientist
reviews it explicitly.
"""

import pytest

from mllc_core.errors import ConflictError
from mllc_core.operations import Core


def _record(core: Core, stage: str, depends_on: tuple[str, ...] = ()) -> str:
    seq = core.journal.last_seq()
    result = core.record_result(
        stage=stage,
        content={"conclusion": f"{stage} draft"},
        depends_on=tuple(depends_on),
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


def _state(core: Core, result_id: str) -> tuple[str, str]:
    for results in core.inspect().results_by_stage.values():
        for r in results:
            if r.result_id == result_id:
                return r.selection, r.validity
    raise KeyError(result_id)


# ---------------------------------------------------------------------------
# Substitution: choosing a new current result preserves the previous one.
# ---------------------------------------------------------------------------
def test_new_current_result_supersedes_previous_without_deleting_it(core: Core) -> None:
    core.initialize()
    r0 = _record(core, "intake")
    _decide(core, r0)
    assert _state(core, r0) == ("vigente", "valido")

    # A second accepted result in the same decision point becomes the
    # current choice; the first is preserved as 'sustituido', not deleted.
    r0b = _record(core, "intake")
    _decide(core, r0b)

    assert _state(core, r0) == ("sustituido", "valido")
    assert _state(core, r0b) == ("vigente", "valido")

    # Both results are still present in the reconstructed view.
    intake_ids = {r.result_id for r in core.inspect().results_by_stage["intake"]}
    assert intake_ids == {r0, r0b}

    # At most one 'vigente' per decision point feeds downstream.
    vigentes = [
        r for r in core.inspect().results_by_stage["intake"] if r.selection == "vigente"
    ]
    assert len(vigentes) == 1


# ---------------------------------------------------------------------------
# Transitive propagation via depends_on.
# ---------------------------------------------------------------------------
def test_substitution_marks_direct_and_transitive_dependents_for_review(core: Core) -> None:
    core.initialize()
    r0 = _record(core, "intake")
    _decide(core, r0)
    r1 = _record(core, "understand", depends_on=(r0,))
    _decide(core, r1)
    r2 = _record(core, "observe", depends_on=(r1,))
    _decide(core, r2)

    # All valid before any substitution.
    assert _state(core, r1)[1] == "valido"
    assert _state(core, r2)[1] == "valido"

    # Supersede the intake result: r1 depends on it directly, r2 transitively.
    r0b = _record(core, "intake")
    _decide(core, r0b)

    assert _state(core, r0) == ("sustituido", "valido")
    assert _state(core, r0b) == ("vigente", "valido")
    # Direct dependent: accepted head, but now needs review -> 'aceptado'.
    assert _state(core, r1) == ("aceptado", "requiere_revision")
    # Transitive dependent through r1.
    assert _state(core, r2) == ("aceptado", "requiere_revision")

    # The affected results are surfaced as blockers, in recording order.
    assert core.inspect().blockers == (r1, r2)


def test_unrelated_results_are_not_marked_for_review(core: Core) -> None:
    core.initialize()
    r0 = _record(core, "intake")
    _decide(core, r0)
    r1 = _record(core, "understand", depends_on=(r0,))
    _decide(core, r1)

    # A second understand revision that does NOT depend on the superseded
    # intake result must stay valid when intake is superseded.
    r0b = _record(core, "intake")
    _decide(core, r0b)

    assert _state(core, r1)[1] == "requiere_revision"
    # r0b itself has no dependents and is untouched.
    assert _state(core, r0b) == ("vigente", "valido")


# ---------------------------------------------------------------------------
# A result awaiting review cannot close its stage or feed downstream.
# ---------------------------------------------------------------------------
def test_result_requiring_review_cannot_close_its_stage(core: Core) -> None:
    core.initialize()
    r0 = _record(core, "intake")
    _decide(core, r0)
    # Record understand but leave it in exploration.
    r1 = _record(core, "understand", depends_on=(r0,))

    # Supersede intake -> r1 now requires review while still unaccepted.
    r0b = _record(core, "intake")
    _decide(core, r0b)
    assert _state(core, r1) == ("en_exploracion", "requiere_revision")

    # Closing it is rejected without mutating the journal.
    seq_before = core.journal.last_seq()
    with pytest.raises(ConflictError):
        _decide(core, r1, "aceptar")
    assert core.journal.last_seq() == seq_before


def test_result_requiring_review_cannot_feed_downstream(core: Core) -> None:
    core.initialize()
    r0 = _record(core, "intake")
    _decide(core, r0)
    r1 = _record(core, "understand", depends_on=(r0,))
    _decide(core, r1)

    # Supersede intake -> understand's head result needs review, so
    # understand has no current result to feed 'observe'.
    r0b = _record(core, "intake")
    _decide(core, r0b)

    seq_before = core.journal.last_seq()
    with pytest.raises(ConflictError):
        _record(core, "observe", depends_on=(r1,))
    assert core.journal.last_seq() == seq_before


# ---------------------------------------------------------------------------
# Clearing the mark: only an explicit action lifts it.
# ---------------------------------------------------------------------------
def test_revalidate_clears_the_review_mark(core: Core) -> None:
    core.initialize()
    r0 = _record(core, "intake")
    _decide(core, r0)
    r1 = _record(core, "understand", depends_on=(r0,))
    r0b = _record(core, "intake")
    _decide(core, r0b)
    assert _state(core, r1)[1] == "requiere_revision"

    # An explicit revalidate lifts the mark; nothing else touched it.
    _decide(core, r1, "revalidar")
    assert _state(core, r1) == ("en_exploracion", "valido")

    # And now it can close its stage.
    result = _decide(core, r1, "aceptar")
    assert result["recorded"] is True
    assert _state(core, r1) == ("vigente", "valido")


def test_recording_a_fresh_revision_clears_the_stage(core: Core) -> None:
    core.initialize()
    r0 = _record(core, "intake")
    _decide(core, r0)
    r1 = _record(core, "understand", depends_on=(r0,))
    _decide(core, r1)

    # Supersede intake: r1 (accepted head of understand) needs review.
    r0b = _record(core, "intake")
    _decide(core, r0b)
    assert _state(core, r1) == ("aceptado", "requiere_revision")
    assert core.inspect().results_by_stage["understand"]
    assert core.inspect().next_recommended_stage == "understand"

    # The Data Scientist addresses the review by recording a fresh revision
    # built on the new current intake result, then accepting it.
    r1b = _record(core, "understand", depends_on=(r0b,))
    _decide(core, r1b)

    assert _state(core, r1b) == ("vigente", "valido")
    assert _state(core, r1) == ("sustituido", "requiere_revision")
    # understand once again has a valid current result, so it feeds forward.
    assert core.inspect().next_recommended_stage == "observe"
    assert core.inspect().blockers == ()


def test_review_mark_is_never_stored_only_derived(core: Core) -> None:
    core.initialize()
    r0 = _record(core, "intake")
    _decide(core, r0)
    r1 = _record(core, "understand", depends_on=(r0,))
    r0b = _record(core, "intake")
    _decide(core, r0b)

    # r1 requires review, yet nothing in the raw journal stores validity.
    assert _state(core, r1)[1] == "requiere_revision"
    for entry in core.journal.read_all():
        if entry.kind == "result_recorded":
            assert "validity" not in entry.payload["header"]
            assert "validity" not in entry.payload["content"]


def test_discarding_the_current_result_marks_its_dependents_for_review(core: Core) -> None:
    core.initialize()
    r0 = _record(core, "intake")
    _decide(core, r0)
    r1 = _record(core, "understand", depends_on=(r0,))
    _decide(core, r1)
    r2 = _record(core, "observe", depends_on=(r1,))
    _decide(core, r2)

    # Discarding the current intake result orphans everything downstream.
    _decide(core, r0, "descartar")

    assert _state(core, r0)[0] == "descartado"
    assert _state(core, r1)[1] == "requiere_revision"
    assert _state(core, r2)[1] == "requiere_revision"


def test_closing_with_a_different_decision_is_blocked_while_review_pending(core: Core) -> None:
    core.initialize()
    r0 = _record(core, "intake")
    _decide(core, r0)
    r1 = _record(core, "understand", depends_on=(r0,))
    _decide(core, r1)  # r1 accepted and vigente

    # Supersede intake so the already-accepted r1 now needs review.
    r0b = _record(core, "intake")
    _decide(core, r0b)
    assert _state(core, r1) == ("aceptado", "requiere_revision")

    # A second, different-kind closing decision must not slip through while
    # the result still requires review.
    seq_before = core.journal.last_seq()
    with pytest.raises(ConflictError):
        _decide(core, r1, "aceptar-condicionalmente")
    assert core.journal.last_seq() == seq_before


def test_later_substitution_re_marks_a_revalidated_result(core: Core) -> None:
    core.initialize()
    r0 = _record(core, "intake")
    _decide(core, r0)
    r1 = _record(core, "understand", depends_on=(r0,))
    _decide(core, r1)
    r2 = _record(core, "observe", depends_on=(r1,))
    _decide(core, r2)

    # First substitution upstream marks the transitive dependent r2.
    r0b = _record(core, "intake")
    _decide(core, r0b)
    assert _state(core, r2)[1] == "requiere_revision"

    # The Data Scientist reviews r2 and revalidates it.
    _decide(core, r2, "revalidar")
    assert _state(core, r2)[1] == "valido"

    # A fresh understand revision supersedes r1, which r2 depends on. That
    # second substitution marks r2 again: revalidation addresses one change,
    # it is not permanent.
    r1b = _record(core, "understand", depends_on=(r0b,))
    _decide(core, r1b)
    assert _state(core, r1) == ("sustituido", "requiere_revision")
    assert _state(core, r2)[1] == "requiere_revision"
