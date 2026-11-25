"""The engineered context the framework composes for a stage's skill.

A stage's scientific work is executed by a bound skill, never by the
framework itself. Before handing the work over, the framework composes an
**engineered context** that aligns the skill with the authority and the
current state: the authority order it works under, the shared result
envelope it fills, the effective golden rules for the stage, and a narrow
projection of the current state — the relevant current results, the
upstream dependency the stage consumes, what is blocked, what still awaits
a decision, and what needs review.

This module owns the *state-derived* half of that context. It projects the
compact view ``inspect`` already derives down to what a skill needs to
start work, and resolves the golden rules that apply to the stage with
their effective force from the catalog. It deliberately does **not** ship
the whole history: prior results, superseded revisions, and opaque payloads
are recovered on demand through ``inspect``, not pushed into every
invocation. It carries no journal internals and no propagation logic — a
skill is aligned by this context, it does not learn how the core keeps
state. The only paths it carries are the ones the harness handed in: where
the stage's artifacts go, never the ``.mllc/`` state root.

It also carries the effective **binding** — which skill does the stage's
work — and the stage's **artifact location**, both resolved by the core
from the harness paths it was given, so every harness receives them the
same way.

The authority artifacts a harness renders (the effective constitution and
the stage contract) are added by the adapter, which knows their native
locations; they travel through the harness's own context mechanism. This
module names the *authority order* abstractly so the composed context is
self-describing without binding the core to any harness layout.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from mllc_core.golden_rules import GoldenRuleCatalog
from mllc_core.schema import (
    RESERVED_ENVELOPE_FIELDS,
    SELECTION_ACEPTADO,
    SELECTION_EN_EXPLORACION,
    SELECTION_VIGENTE,
    STAGES,
    VALIDITY_REQUIERE_REVISION,
    envelope_projection,
    is_optional_stage,
    is_valid_stage,
    stage_index,
)

if TYPE_CHECKING:  # pragma: no cover - typing only
    from mllc_core.operations import InspectView, ResultView

# The four authorities, strongest first. A skill is aligned to this order;
# it never reorders it, and it never promotes its own output above a higher
# authority. Named abstractly on purpose: the concrete constitution and
# contract artifacts are rendered by the harness adapter, not the core.
AUTHORITY_ORDER: tuple[str, ...] = (
    "effective_constitution",
    "stage_contract",
    "golden_rule",
    "stage_result",
)

# Selections that mean a result still owes the Data Scientist a decision:
# one recorded but not yet closed, and one accepted but left needing review
# by a later change.
_PENDING_SELECTIONS: tuple[str, ...] = (SELECTION_EN_EXPLORACION, SELECTION_ACEPTADO)


def _result_summary(result: "ResultView") -> dict[str, Any]:
    """A skill-facing summary of one result.

    Carries the identity, the stage, the declared upstream, the recognized
    envelope fields, and the derived selection and validity — never the
    opaque scientific payload, which is recovered on demand. A skill reads
    what a result concluded and where it sits; it does not re-derive
    selection or validity, and it never receives the machinery behind them.
    """
    return {
        "result_id": result.result_id,
        "stage": result.stage,
        "depends_on": list(result.depends_on),
        "envelope": envelope_projection(result.content),
        "selection": result.selection,
        "validity": result.validity,
    }


# Stage status in the orientation block: a stage with a current result is
# closed, one with a result still on the table is in progress, and one with
# neither has not started.
STAGE_CERRADA = "cerrada"
STAGE_EN_CURSO = "en_curso"
STAGE_SIN_INICIAR = "sin_iniciar"

# How a skill asks for more than the context carries. Named by operation,
# not by executable, so every harness hands the same guidance; the harness's
# operations protocol names the command that runs them.
MORE_CONTEXT: dict[str, str] = {
    "stage_result": (
        "inspect --stage <stage>: the current result of that stage, complete "
        "(content, opaque payload and artifact references)"
    ),
    "result": (
        "inspect --result-id <result_id>: that result, complete, whatever its "
        "selection"
    ),
    "overview": "inspect: the compact view of every stage and result",
}

STATE_GUIDANCE = (
    "MLLC keeps the initiative's state. Read it only through inspect; never "
    "open the state root or search the filesystem for earlier stages' work."
)

_ON_THE_TABLE: tuple[str, ...] = (SELECTION_VIGENTE, *_PENDING_SELECTIONS)


def _orientation(
    view: "InspectView", artifact_location: dict[str, Any] | None
) -> dict[str, Any]:
    """Where the initiative stands and how to ask for more.

    Lists every stage in order with its status and the results still on the
    table, names the stage the initiative is at, and says where the state
    and the stage's artifacts live.
    """
    stages: list[dict[str, Any]] = []
    for stage in STAGES:
        results = view.results_by_stage.get(stage, ())
        current = next((r for r in results if r.selection == SELECTION_VIGENTE), None)
        on_table = [r.result_id for r in results if r.selection in _ON_THE_TABLE]
        if current is not None:
            status = STAGE_CERRADA
        elif on_table:
            status = STAGE_EN_CURSO
        else:
            status = STAGE_SIN_INICIAR
        stages.append(
            {
                "stage": stage,
                "status": status,
                "optional": is_optional_stage(stage),
                "current_result_id": None if current is None else current.result_id,
                "result_ids": on_table,
            }
        )
    return {
        "stages": stages,
        "current_stage": view.next_recommended_stage,
        "optional_next_stage": view.optional_next_stage,
        "state": STATE_GUIDANCE,
        "artifacts": None if artifact_location is None else dict(artifact_location),
        "more_context": dict(MORE_CONTEXT),
    }


@dataclass(frozen=True)
class EngineeredContext:
    """The state-derived context handed to a stage's bound skill.

    ``upstream`` is the current result the stage consumes (its immediate
    predecessor's current result), or ``None`` for the first stage.
    ``current_path`` is the spine of current results that feed the pipeline
    so far. ``pending_decisions`` and ``changes_needing_review`` surface
    exactly what the Data Scientist still owes and what a change left
    needing review, so a skill can reason about the frontier without
    reading the whole journal.
    """

    stage: str
    next_recommended_stage: str | None
    authority_order: tuple[str, ...]
    envelope_contract: tuple[str, ...]
    upstream: dict[str, Any] | None
    current_path: tuple[dict[str, Any], ...]
    pending_decisions: tuple[dict[str, Any], ...]
    changes_needing_review: tuple[dict[str, Any], ...]
    blockers: tuple[str, ...]
    effective_golden_rules: tuple[dict[str, Any], ...]
    last_seq: int
    binding: dict[str, Any] | None = None
    artifact_location: dict[str, Any] | None = None
    artifact_refs: tuple[dict[str, Any], ...] = ()
    orientation: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "next_recommended_stage": self.next_recommended_stage,
            "authority_order": list(self.authority_order),
            "envelope_contract": list(self.envelope_contract),
            "upstream": self.upstream,
            "current_path": list(self.current_path),
            "pending_decisions": list(self.pending_decisions),
            "changes_needing_review": list(self.changes_needing_review),
            "blockers": list(self.blockers),
            "effective_golden_rules": list(self.effective_golden_rules),
            "last_seq": self.last_seq,
            "binding": self.binding,
            "artifact_location": self.artifact_location,
            "artifact_refs": list(self.artifact_refs),
            "orientation": self.orientation,
        }


def _effective_golden_rules_for_stage(
    catalog: GoldenRuleCatalog, stage: str
) -> tuple[dict[str, Any], ...]:
    """The golden rules that apply to ``stage``, with resolved force.

    A newer version of a rule replaces the older ones: only the highest
    version of each id is considered, picked over the whole catalog before
    the stage filter, so an older version never reappears in a stage the
    newer one left. The highest version wins whatever its status — a draft
    ``v2`` over an active ``v1`` leaves the rule as a suggestion. Older
    versions stay in the catalog and still resolve by ``(id, version)``.

    A rule applies when its applicability names this stage, or names no
    stage at all (a rule that applies everywhere). The effective force is
    resolved by the catalog, never chosen here — a draft rule resolves to a
    suggestion whatever its default force, so the composed context never
    presents a draft rule as if it could block.
    """
    highest: dict[str, int] = {}
    for rule in catalog.rules:
        highest[rule.id] = max(rule.version, highest.get(rule.id, 0))
    applicable: list[dict[str, Any]] = []
    for rule in catalog.rules:
        if rule.version != highest[rule.id]:
            continue
        rule_stage = rule.applicability.get("stage")
        if rule_stage is not None and rule_stage != stage:
            continue
        effective_force, _ = catalog.resolve_effective_force(rule.id, rule.version)
        applicable.append(
            {
                "rule_id": rule.id,
                "rule_version": rule.version,
                "effective_force": effective_force,
                "mechanism": rule.mechanism,
                "status": rule.status,
                "applicability": dict(rule.applicability),
                "statement": rule.statement,
            }
        )
    return tuple(applicable)


def compose_engineered_context(
    view: "InspectView",
    catalog: GoldenRuleCatalog,
    stage: str,
    *,
    binding: dict[str, Any] | None = None,
    artifact_location: dict[str, Any] | None = None,
) -> EngineeredContext:
    """Compose the state-derived engineered context for ``stage``.

    Projects the compact view down to what a skill needs to start the
    stage's work, and resolves the golden rules for the stage. Raises
    ``ValueError`` for an unknown stage; the caller validates against
    ``STAGES``.
    """
    if not is_valid_stage(stage):
        raise ValueError(f"unknown stage {stage!r}")

    all_results: list[ResultView] = [
        r for results in view.results_by_stage.values() for r in results
    ]
    by_id = {r.result_id: r for r in all_results}

    # Relevant current results: the spine of current (vigente) results that
    # feeds the pipeline so far. Nothing superseded or discarded rides along.
    current_path = tuple(
        _result_summary(by_id[rid]) for rid in view.current_path if rid in by_id
    )

    # The upstream dependency the stage consumes: its immediate
    # predecessor's current result. The first stage consumes none.
    upstream: dict[str, Any] | None = None
    idx = stage_index(stage)
    if idx > 0:
        predecessor = STAGES[idx - 1]
        predecessor_results = view.results_by_stage.get(predecessor, ())
        vigente = next(
            (r for r in predecessor_results if r.selection == SELECTION_VIGENTE),
            None,
        )
        if vigente is not None:
            upstream = _result_summary(vigente)

    # What the Data Scientist still owes a decision on, and what a change
    # left needing review — surfaced as summaries so a skill can act on the
    # frontier without reading prior history. Both are limited to results
    # still on the table: a superseded or discarded result needs no action
    # to proceed, so it is neither pending nor a change to review.
    pending_decisions = tuple(
        _result_summary(r) for r in all_results if r.selection in _PENDING_SELECTIONS
    )
    changes_needing_review = tuple(
        _result_summary(r)
        for r in all_results
        if r.validity == VALIDITY_REQUIERE_REVISION
        and r.selection in _PENDING_SELECTIONS
    )

    # The artifact references of every result on the current path, in stage
    # order, so a stage reads what any earlier stage produced — not only its
    # immediate predecessor. Each reference travels exactly as recorded. Only
    # current results contribute: a superseded or discarded result is not on
    # the path, so its references never reach the skill.
    artifact_refs = tuple(
        {
            "result_id": rid,
            "stage": by_id[rid].stage,
            "refs": list(by_id[rid].artifact_refs),
        }
        for rid in view.current_path
        if rid in by_id
    )

    effective_rules = _effective_golden_rules_for_stage(catalog, stage)

    return EngineeredContext(
        stage=stage,
        next_recommended_stage=view.next_recommended_stage,
        authority_order=AUTHORITY_ORDER,
        envelope_contract=RESERVED_ENVELOPE_FIELDS,
        upstream=upstream,
        current_path=current_path,
        pending_decisions=pending_decisions,
        changes_needing_review=changes_needing_review,
        blockers=view.blockers,
        effective_golden_rules=effective_rules,
        last_seq=view.last_seq,
        binding=binding,
        artifact_location=artifact_location,
        artifact_refs=artifact_refs,
        orientation=_orientation(view, artifact_location),
    )
