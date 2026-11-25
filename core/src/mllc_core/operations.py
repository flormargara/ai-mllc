"""Typed logical operations: the only way to mutate canonical state.

``Core`` wraps a ``Journal`` and exposes ``initialize``, ``inspect``,
``record_result``, ``decide``, and ``migrate``. Selection state and
validity are never stored as flags: ``inspect`` derives them fresh from
the journal every time it is called by replaying it in order, so that a
substitution that supersedes one result and the review it triggers on the
results that depended on it fall out of the same append-only history.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mllc_core.artifacts import unreferenced_outputs
from mllc_core.bindings import BindingCatalog
from mllc_core.context import EngineeredContext, compose_engineered_context
from mllc_core.errors import ConflictError, NotFoundError, ValidationError
from mllc_core.golden_rules import (
    BLOCKING_OUTCOME_KINDS,
    FORCE_BLOQUEANTE,
    GoldenRuleCatalog,
    validate_verifier_result,
)
from mllc_core.harness import HarnessPaths
from mllc_core.journal import Journal, JournalEntry
from mllc_core.schema import (
    ATTEST_DECISION_KIND,
    CLOSING_DECISION_KINDS,
    DECISION_KINDS,
    ENTRY_DECISION_RECORDED,
    ENTRY_INITIATIVE_CREATED,
    ENTRY_RESULT_RECORDED,
    ENTRY_RULE_EVALUATION_RECORDED,
    JOURNAL_SCHEMA_VERSION,
    REVALIDATE_DECISION_KIND,
    SELECTION_ACEPTADO,
    SELECTION_DESCARTADO,
    SELECTION_EN_EXPLORACION,
    SELECTION_SUSTITUIDO,
    SELECTION_VIGENTE,
    STAGES,
    VALIDITY_REQUIERE_REVISION,
    VALIDITY_VALIDO,
    ResultHeader,
    auto_artifact_ref,
    envelope_projection,
    is_optional_stage,
    is_valid_stage,
    stage_index,
    upgrade_artifact_refs,
    validate_artifact_refs,
    validate_envelope,
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


@dataclass(frozen=True)
class ResultView:
    result_id: str
    stage: str
    depends_on: tuple[str, ...]
    artifact_refs: tuple[dict[str, Any], ...]
    rule_evaluations: tuple[dict[str, Any], ...]
    content: dict[str, Any]
    recorded_at: str
    decisions: tuple[dict[str, Any], ...]
    selection: str
    validity: str
    binding: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "result_id": self.result_id,
            "stage": self.stage,
            "binding": self.binding,
            "depends_on": list(self.depends_on),
            "artifact_refs": list(self.artifact_refs),
            "rule_evaluations": list(self.rule_evaluations),
            "envelope": envelope_projection(self.content),
            "content": self.content,
            "recorded_at": self.recorded_at,
            "decisions": list(self.decisions),
            "selection": self.selection,
            "validity": self.validity,
        }


@dataclass(frozen=True)
class InspectView:
    initiative_id: str
    created_at: str
    current_path: tuple[str, ...]
    next_recommended_stage: str | None
    optional_next_stage: str | None
    blockers: tuple[str, ...]
    results_by_stage: dict[str, tuple[ResultView, ...]]
    last_seq: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "initiative_id": self.initiative_id,
            "created_at": self.created_at,
            "current_path": list(self.current_path),
            "next_recommended_stage": self.next_recommended_stage,
            "optional_next_stage": self.optional_next_stage,
            "blockers": list(self.blockers),
            "results_by_stage": {
                stage: [r.to_dict() for r in results]
                for stage, results in self.results_by_stage.items()
            },
            "last_seq": self.last_seq,
        }


class Core:
    """The deterministic core. One instance per ``.mllc/`` root."""

    def __init__(
        self,
        root: Path,
        catalog: GoldenRuleCatalog | None = None,
        *,
        harness: HarnessPaths | None = None,
        bindings: BindingCatalog | None = None,
    ) -> None:
        self.root = Path(root)
        self.journal = Journal(self.root)
        self.catalog = catalog if catalog is not None else GoldenRuleCatalog.empty()
        # The locations the harness adapter hands in. The core reads and
        # derives from them; it never assumes a harness layout.
        self.harness = harness if harness is not None else HarnessPaths()
        # An explicit binding configuration wins over the one found in the
        # harness configuration directory.
        self.bindings = bindings

    def effective_bindings(self) -> BindingCatalog:
        """The binding configuration in force: the explicit one, else the
        project's file in the harness configuration directory, else the
        reference defaults."""
        if self.bindings is not None:
            return self.bindings
        return BindingCatalog.load(self.harness.binding_config_file())

    # ------------------------------------------------------------------
    # initialize
    # ------------------------------------------------------------------
    def initialize(self, *, expected_last_seq: int | None = None) -> dict[str, Any]:
        """Create or retrieve the initiative for this ``.mllc/`` root.

        Idempotent: if an ``initiative_created`` entry already exists,
        returns it unchanged instead of creating a second one. The
        initiative id is generated here and persisted in the first
        journal entry; it never derives from git branches, directory
        names, or ``specs/``.
        """
        entries = self.journal.read_all()
        existing = next((e for e in entries if e.kind == ENTRY_INITIATIVE_CREATED), None)
        if existing is not None:
            return {"initiative_id": existing.payload["initiative_id"], "created": False}

        if expected_last_seq is None:
            expected_last_seq = self.journal.last_seq()

        initiative_id = _new_id("initiative")
        entry = JournalEntry(
            seq=0,  # stamped by journal.append
            kind=ENTRY_INITIATIVE_CREATED,
            recorded_at=_now(),
            schema_version=JOURNAL_SCHEMA_VERSION,
            payload={"initiative_id": initiative_id},
        )
        self.journal.append(expected_last_seq=expected_last_seq, entry=entry)
        return {"initiative_id": initiative_id, "created": True}

    # ------------------------------------------------------------------
    # inspect
    # ------------------------------------------------------------------
    def inspect(self) -> InspectView:
        entries = self.journal.read_all()
        initiative_entry = next(
            (e for e in entries if e.kind == ENTRY_INITIATIVE_CREATED), None
        )
        if initiative_entry is None:
            raise NotFoundError("no initiative has been initialized in this .mllc/ root")

        results_by_id: dict[str, dict[str, Any]] = {}
        result_order: list[str] = []
        decisions_by_result: dict[str, list[dict[str, Any]]] = {}

        for e in entries:
            if e.kind == ENTRY_RESULT_RECORDED:
                header = e.payload["header"]
                rid = header["result_id"]
                results_by_id[rid] = {
                    "header": header,
                    "content": e.payload["content"],
                    "recorded_at": e.recorded_at,
                }
                result_order.append(rid)
                decisions_by_result.setdefault(rid, [])
            elif e.kind == ENTRY_DECISION_RECORDED:
                rid = e.payload["result_id"]
                decisions_by_result.setdefault(rid, []).append(e.payload)

        states = _derive_states(entries)

        results_by_stage: dict[str, list[ResultView]] = {stage: [] for stage in STAGES}
        for rid in result_order:
            r = results_by_id[rid]
            header = r["header"]
            stage = header["stage"]
            decisions = decisions_by_result.get(rid, [])
            selection, validity = states[rid]
            results_by_stage.setdefault(stage, []).append(
                ResultView(
                    result_id=rid,
                    stage=stage,
                    depends_on=tuple(header.get("depends_on", [])),
                    artifact_refs=upgrade_artifact_refs(
                        header.get("artifact_refs", []),
                        header.get("schema_version", 1),
                    ),
                    rule_evaluations=tuple(header.get("rule_evaluations", [])),
                    content=r["content"],
                    recorded_at=r["recorded_at"],
                    decisions=tuple(decisions),
                    selection=selection,
                    validity=validity,
                    binding=header.get("binding"),
                )
            )

        # The current path is the spine of "vigente" results, one per stage,
        # stopping at the first stage that has no valid current result. A
        # result awaiting review is not "vigente", so the path stops before
        # it: nothing downstream of an unreviewed change is on the path.
        current_path: list[str] = []
        for stage in STAGES:
            stage_results = results_by_stage.get(stage, [])
            vigente = next(
                (r for r in stage_results if r.selection == SELECTION_VIGENTE), None
            )
            if vigente is None:
                break
            current_path.append(vigente.result_id)

        # Blockers surface exactly what the substitution left needing review
        # and is still on the table (in exploration or the accepted head),
        # so the Data Scientist can reason about what got affected without
        # reading the whole history. A superseded or discarded result needs
        # no review to proceed, so it is not a blocker.
        blocking_selections = (SELECTION_EN_EXPLORACION, SELECTION_ACEPTADO)
        blockers: list[str] = [
            r.result_id
            for r in (
                r for stage_results in results_by_stage.values() for r in stage_results
            )
            if r.validity == VALIDITY_REQUIERE_REVISION
            and r.selection in blocking_selections
        ]
        blockers = [rid for rid in result_order if rid in set(blockers)]

        next_stage = _next_recommended_stage(results_by_stage)
        optional_stage = _optional_next_stage(results_by_stage)

        return InspectView(
            initiative_id=initiative_entry.payload["initiative_id"],
            created_at=initiative_entry.recorded_at,
            current_path=tuple(current_path),
            next_recommended_stage=next_stage,
            optional_next_stage=optional_stage,
            blockers=tuple(blockers),
            results_by_stage={s: tuple(v) for s, v in results_by_stage.items()},
            last_seq=self.journal.last_seq(),
        )

    # ------------------------------------------------------------------
    # inspect a stage or a result
    # ------------------------------------------------------------------
    def inspect_stage(self, stage: str) -> ResultView:
        """The current (vigente) result of ``stage``, complete.

        Rejects an unknown stage as a validation error. A stage with no
        current result is ``not_found``; the error names the stage's results
        still on the table so the caller can ask for one by id.
        """
        if not is_valid_stage(stage):
            raise ValidationError(
                f"unknown stage {stage!r}", stage=stage, valid_stages=list(STAGES)
            )
        results = self.inspect().results_by_stage.get(stage, ())
        current = next((r for r in results if r.selection == SELECTION_VIGENTE), None)
        if current is None:
            on_table = (SELECTION_EN_EXPLORACION, SELECTION_ACEPTADO)
            raise NotFoundError(
                f"stage {stage!r} has no current (vigente) result",
                stage=stage,
                result_ids=[r.result_id for r in results if r.selection in on_table],
            )
        return current

    def inspect_result(self, result_id: str) -> ResultView:
        """One recorded result, complete, whatever its selection.

        A result id that was never recorded is ``not_found``.
        """
        view = self.inspect()
        for results in view.results_by_stage.values():
            for r in results:
                if r.result_id == result_id:
                    return r
        raise NotFoundError(
            f"no result {result_id!r} has been recorded", result_id=result_id
        )

    # ------------------------------------------------------------------
    # compose_context
    # ------------------------------------------------------------------
    def compose_context(self, stage: str) -> EngineeredContext:
        """Compose the state-derived engineered context for ``stage``.

        The framework never does a stage's scientific work itself; it hands
        the work to a bound skill inside this context. This method builds
        the part the core owns: the authority order, the shared envelope
        contract, the effective golden rules for the stage (force resolved
        from the catalog), and a narrow projection of the current state —
        the relevant current results, the upstream dependency, what is
        blocked, what awaits a decision, and what needs review. Prior
        history and opaque payloads stay out; they are recovered on demand
        through ``inspect``. It also resolves the stage's effective binding
        and its artifact location from the harness paths. The harness
        adapter adds the constitution and stage-contract references it
        renders natively.

        Rejects an unknown stage, or a stage the binding configuration does
        not bind, as a structured validation error; requires an initialized
        initiative (``inspect`` raises otherwise).
        """
        if not is_valid_stage(stage):
            raise ValidationError(
                f"unknown stage {stage!r}", stage=stage, valid_stages=list(STAGES)
            )
        view = self.inspect()
        binding = self.effective_bindings().resolve(stage)
        return compose_engineered_context(
            view,
            self.catalog,
            stage,
            binding=binding.to_dict(),
            artifact_location=self.harness.artifact_location(stage),
        )

    # ------------------------------------------------------------------
    # record_result
    # ------------------------------------------------------------------
    def record_result(
        self,
        *,
        stage: str,
        content: dict[str, Any],
        depends_on: tuple[str, ...] = (),
        artifact_refs: tuple[dict[str, Any], ...] = (),
        rule_evaluations: tuple[dict[str, Any], ...] = (),
        expected_last_seq: int,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Append a result envelope. Rejects an out-of-order stage
        transition (e.g. recording ``dataset`` before ``features`` was
        accepted) as a structured conflict without mutating the journal.

        Every declared artifact reference must carry ``location``,
        ``description`` and ``skill`` (``role`` optional); a malformed one
        is rejected before anything is written. Files under the stage's
        artifact directory that no declared reference names — and that no
        earlier result of the stage already references — are registered
        too, without a description and attributed to the stage's nuclear
        skill; ``scratch/`` and hidden files are left out. The header keeps
        the effective binding resolved for the stage, so a stage the
        binding configuration does not bind is rejected.
        """
        if not is_valid_stage(stage):
            raise ValidationError(f"unknown stage {stage!r}", stage=stage, valid_stages=list(STAGES))
        if not isinstance(content, dict):
            raise ValidationError("content must be a dict of opaque fields")
        validate_envelope(content)
        declared_refs = validate_artifact_refs(artifact_refs)

        view = self.inspect()
        initiative_id = view.initiative_id

        idx = stage_index(stage)
        if idx > 0:
            predecessor = STAGES[idx - 1]
            predecessor_results = view.results_by_stage.get(predecessor, ())
            # Only a "vigente" (accepted, current, and valid) predecessor
            # result may feed a downstream stage. A predecessor whose result
            # is awaiting review is not "vigente", so it cannot feed forward
            # until the Data Scientist reviews it.
            closed = any(
                r.selection == SELECTION_VIGENTE for r in predecessor_results
            )
            if not closed:
                raise ConflictError(
                    f"cannot record a result for stage {stage!r}: its "
                    f"predecessor stage {predecessor!r} has no current "
                    "(vigente) result yet",
                    stage=stage,
                    predecessor=predecessor,
                )

        if idempotency_key is not None:
            for stage_results in view.results_by_stage.values():
                for r in stage_results:
                    if r.content.get("_idempotency_key") == idempotency_key:
                        return {"result_id": r.result_id, "created": False}

        binding = self.effective_bindings().resolve(stage)
        stage_dir = self.harness.artifact_location(stage)["stage_dir"]
        project_root = self.root.absolute().parent
        # A file an earlier result of this stage already references is that
        # result's output, not an unreferenced one of this result.
        earlier_locations = [
            ref["location"]
            for r in view.results_by_stage.get(stage, ())
            for ref in r.artifact_refs
            if isinstance(ref, dict) and isinstance(ref.get("location"), str)
        ]
        auto_refs = tuple(
            auto_artifact_ref(location, binding.nuclear)
            for location in unreferenced_outputs(
                project_root,
                stage_dir,
                [r["location"] for r in declared_refs] + earlier_locations,
            )
        )

        result_id = _new_id("result")
        stamped_content = dict(content)
        if idempotency_key is not None:
            stamped_content["_idempotency_key"] = idempotency_key

        header = ResultHeader(
            result_id=result_id,
            initiative_id=initiative_id,
            stage=stage,
            schema_version=JOURNAL_SCHEMA_VERSION,
            depends_on=tuple(depends_on),
            artifact_refs=declared_refs + auto_refs,
            rule_evaluations=tuple(rule_evaluations),
            binding=binding.to_dict(),
        )
        entry = JournalEntry(
            seq=0,
            kind=ENTRY_RESULT_RECORDED,
            recorded_at=_now(),
            schema_version=JOURNAL_SCHEMA_VERSION,
            payload={"header": header.to_dict(), "content": stamped_content},
        )
        self.journal.append(expected_last_seq=expected_last_seq, entry=entry)
        return {"result_id": result_id, "created": True}

    # ------------------------------------------------------------------
    # decide
    # ------------------------------------------------------------------
    def decide(
        self,
        *,
        result_id: str,
        decision: str,
        decided_by: str,
        rationale: str | None = None,
        expected_last_seq: int,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Append a decision attributed to the Data Scientist, referencing
        an existing result. Rejects deciding on a result that was never
        recorded (out-of-order transition) without mutating the journal.
        """
        if decision not in DECISION_KINDS:
            raise ValidationError(
                f"unknown decision {decision!r}", decision=decision, valid_decisions=list(DECISION_KINDS)
            )

        view = self.inspect()
        all_results = [r for results in view.results_by_stage.values() for r in results]
        target = next((r for r in all_results if r.result_id == result_id), None)
        if target is None:
            raise ConflictError(
                "cannot decide on a result that has not been recorded yet",
                result_id=result_id,
            )

        if idempotency_key is not None:
            for d in target.decisions:
                if d.get("_idempotency_key") == idempotency_key:
                    return {"recorded": False, "result_id": result_id}

        if decision == ATTEST_DECISION_KIND:
            # Attestation is the deployment stage's second close part: the
            # Data Scientist confirms the external deployment happened. It is
            # meaningful only there, and only on a result whose plan was
            # already accepted — it promotes an `aceptado` deployment result
            # to `vigente`, it never opens or closes any other stage.
            if not is_optional_stage(target.stage):
                raise ConflictError(
                    "only an optional deployment result may be attested; "
                    "attestation records the Data Scientist's confirmation "
                    "that the external deployment happened and was confirmed",
                    result_id=result_id,
                    stage=target.stage,
                )
            accepted = any(
                d["decision"] in CLOSING_DECISION_KINDS for d in target.decisions
            )
            if not accepted:
                raise ConflictError(
                    "cannot attest a deployment result before its plan and "
                    "artifacts are accepted; accept the plan first, then "
                    "attest that the external deployment was confirmed",
                    result_id=result_id,
                )
            if target.selection == SELECTION_VIGENTE:
                # Already current on a standing attestation: repeating it must
                # not duplicate it. A deployment that is only `aceptado`
                # (never attested, or whose attestation was dropped when its
                # upstream changed) still needs a fresh attestation, so it is
                # not short-circuited here.
                return {"recorded": False, "result_id": result_id}

        if decision in CLOSING_DECISION_KINDS:
            existing_close = next(
                (d for d in target.decisions if d["decision"] in CLOSING_DECISION_KINDS),
                None,
            )
            if existing_close is not None and existing_close["decision"] == decision:
                # Repeating a public close operation must not duplicate it.
                return {"recorded": False, "result_id": result_id}
            if target.validity == VALIDITY_REQUIERE_REVISION:
                # A result awaiting review cannot be used to close its stage.
                # The Data Scientist must review it first, either with an
                # explicit `revalidar` decision or by recording a new
                # revision. Nothing lifts the mark implicitly.
                raise ConflictError(
                    "cannot close a stage with a result that requires "
                    "revision; revalidate it (decision 'revalidar') or "
                    "record a new revision before closing",
                    result_id=result_id,
                    validity=target.validity,
                )

        payload: dict[str, Any] = {
            "result_id": result_id,
            "decision": decision,
            "decided_by": decided_by,
            "rationale": rationale,
        }
        if idempotency_key is not None:
            payload["_idempotency_key"] = idempotency_key

        entry = JournalEntry(
            seq=0,
            kind=ENTRY_DECISION_RECORDED,
            recorded_at=_now(),
            schema_version=JOURNAL_SCHEMA_VERSION,
            payload=payload,
        )
        self.journal.append(expected_last_seq=expected_last_seq, entry=entry)
        return {"recorded": True, "result_id": result_id}

    # ------------------------------------------------------------------
    # evaluate_golden_rule
    # ------------------------------------------------------------------
    def evaluate_golden_rule(
        self,
        *,
        result_id: str,
        rule_id: str,
        rule_version: int,
        mechanism: str,
        outcome: str,
        applicability: dict[str, Any] | None = None,
        evidence: str | list[str] | None = None,
        expected_last_seq: int,
        idempotency_key: str | None = None,
        **verifier_fields: Any,
    ) -> dict[str, Any]:
        """Validate a verifier's result, resolve its effective force from
        the catalog, record the evaluation, and apply its effect.

        The verifier reports mechanism, applicability, outcome, and
        evidence; it never reports a force. The effective force always
        comes from ``self.catalog`` by ``(rule_id, rule_version)`` — a
        payload that tries to smuggle a force under any spelling is
        rejected before the catalog is even consulted. Only an active
        rule whose effective force is "bloqueante" and whose outcome is
        "no_cumple" or "evidencia_insuficiente" marks the target result
        as requiring review, reusing the same mechanism a substitution
        does: it does not freeze the rest of the work, and it is cleared
        the same way (``revalidar`` or a fresh revision).
        """
        payload = {
            "mechanism": mechanism,
            "outcome": outcome,
            "applicability": applicability or {},
        }
        if evidence is not None:
            payload["evidence"] = evidence
        # Any extra field a verifier tried to hand in — most importantly a
        # force under any spelling — is folded into the payload so the
        # contract validator, not the method signature, is what rejects it.
        payload.update(verifier_fields)
        validate_verifier_result(payload)

        view = self.inspect()
        all_results = [r for results in view.results_by_stage.values() for r in results]
        target = next((r for r in all_results if r.result_id == result_id), None)
        if target is None:
            raise ConflictError(
                "cannot evaluate a golden rule against a result that has "
                "not been recorded yet",
                result_id=result_id,
            )

        if idempotency_key is not None:
            # rule_evaluations on the header is a caller-supplied reference
            # list, not the source of truth for idempotency; the recorded
            # evaluation entries are.
            for entry in self.journal.read_all():
                if entry.kind == ENTRY_RULE_EVALUATION_RECORDED and entry.payload.get(
                    "_idempotency_key"
                ) == idempotency_key:
                    return {
                        "evaluation_id": entry.payload["evaluation_id"],
                        "created": False,
                        "effective_force": entry.payload["effective_force"],
                        "outcome": entry.payload["outcome"],
                    }

        effective_force, rule = self.catalog.resolve_effective_force(rule_id, rule_version)

        evaluation_id = _new_id("evaluation")
        entry_payload: dict[str, Any] = {
            "evaluation_id": evaluation_id,
            "result_id": result_id,
            "rule_id": rule_id,
            "rule_version": rule_version,
            "rule_status": rule.status,
            "mechanism": mechanism,
            "applicability": applicability or {},
            "outcome": outcome,
            "evidence": evidence if evidence is not None else [],
            "effective_force": effective_force,
        }
        if idempotency_key is not None:
            entry_payload["_idempotency_key"] = idempotency_key

        entry = JournalEntry(
            seq=0,
            kind=ENTRY_RULE_EVALUATION_RECORDED,
            recorded_at=_now(),
            schema_version=JOURNAL_SCHEMA_VERSION,
            payload=entry_payload,
        )
        self.journal.append(expected_last_seq=expected_last_seq, entry=entry)
        return {
            "evaluation_id": evaluation_id,
            "created": True,
            "effective_force": effective_force,
            "outcome": outcome,
        }

    # ------------------------------------------------------------------
    # migrate
    # ------------------------------------------------------------------
    def migrate(self) -> dict[str, Any]:
        """Stub seam: the real migration is future work.

        This exists so every journal entry can stamp a schema version
        and there is a documented place to plug in a real migration
        later, without changing the public operation surface.
        """
        return {
            "migrated": False,
            "reason": "migrate is a stub seam in this version; no migration is implemented",
            "current_schema_version": JOURNAL_SCHEMA_VERSION,
        }


def _derive_states(entries: list[JournalEntry]) -> dict[str, tuple[str, str]]:
    """Replay the journal in order and derive every result's selection and
    validity. Returns ``{result_id: (selection, validity)}``.

    Neither value is stored: both are reconstructed from the append-only
    history each time. Two dynamics fall out of a single forward pass:

    * **Substitution.** Within a decision point (stage), the current choice
      is the most recently recorded result that carries a closing decision.
      When a closing decision makes a later-recorded result the new head,
      the previous head is superseded (``sustituido``) rather than deleted.
    * **Review propagation.** The moment a result is superseded, every
      result that depended on it — directly or transitively via
      ``depends_on`` — is marked ``requiere_revision``. The mark is never
      lifted implicitly: only an explicit ``revalidar`` decision on the
      affected result, or recording a fresh revision (which is valid on
      arrival), clears it. Because the pass is ordered, a later
      substitution can re-mark a result the Data Scientist already
      revalidated.

    A freshly recorded result is valid on arrival, so a substitution only
    reaches the results that already existed when it happened, not future
    work the Data Scientist deliberately builds on the new head.

    The optional deployment stage closes in two parts: accepting its plan
    makes the result the accepted head (``aceptado``), and only the Data
    Scientist's ``atestar`` promotes it to ``vigente``. Until it is attested
    an accepted deployment head stays ``aceptado``, so nothing treats an
    un-attested deployment as the current solution. When review propagates
    to an attested deployment (its upstream was superseded or discarded),
    the attestation is dropped with the same pass: a bare ``revalidar`` then
    leaves it ``aceptado``, and only a fresh ``atestar`` against the new
    upstream returns it to ``vigente``.
    """
    stage_of: dict[str, str] = {}
    order: list[str] = []
    closed: set[str] = set()
    discarded: set[str] = set()
    attested: set[str] = set()
    validity: dict[str, str] = {}
    # Reverse dependency edges: dependents[x] = results that declared a
    # direct dependency on x. Built as results arrive, so a substitution
    # only sees dependents recorded before it.
    dependents: dict[str, set[str]] = {}

    def head_of(stage: str) -> str | None:
        candidates = [
            rid
            for rid in order
            if stage_of[rid] == stage and rid in closed and rid not in discarded
        ]
        return candidates[-1] if candidates else None

    def propagate_review(superseded: str) -> None:
        stack = list(dependents.get(superseded, ()))
        seen: set[str] = set()
        while stack:
            dep = stack.pop()
            if dep in seen:
                continue
            seen.add(dep)
            validity[dep] = VALIDITY_REQUIERE_REVISION
            # An attestation confirms a deployment that happened against a
            # specific upstream. When that upstream is superseded, the
            # attestation no longer stands: drop it so the deployment cannot
            # return to `vigente` on the strength of the stale attestation.
            # Clearing the review mark alone (`revalidar`) leaves it
            # `aceptado`; returning to `vigente` requires a fresh `atestar`
            # against the new upstream.
            attested.discard(dep)
            stack.extend(dependents.get(dep, ()))

    for e in entries:
        if e.kind == ENTRY_RESULT_RECORDED:
            header = e.payload["header"]
            rid = header["result_id"]
            stage_of[rid] = header["stage"]
            order.append(rid)
            validity[rid] = VALIDITY_VALIDO
            for dep in header.get("depends_on", []):
                dependents.setdefault(dep, set()).add(rid)
        elif e.kind == ENTRY_DECISION_RECORDED:
            rid = e.payload["result_id"]
            decision = e.payload["decision"]
            if rid not in stage_of:
                continue  # defensive: decision references an unknown result
            if decision == "descartar":
                # Discarding the current (feeding) result orphans whatever
                # depended on it, exactly as a substitution does, so its
                # direct and transitive dependents need review. Discarding a
                # result that was not the current head feeds nothing, so it
                # propagates nothing.
                stage = stage_of[rid]
                was_head = head_of(stage) == rid
                discarded.add(rid)
                if was_head:
                    propagate_review(rid)
            elif decision == REVALIDATE_DECISION_KIND:
                validity[rid] = VALIDITY_VALIDO
            elif decision == ATTEST_DECISION_KIND:
                # The second part of the deployment close: it promotes an
                # already-accepted head to current. It does not close, so it
                # never supersedes a prior head on its own.
                attested.add(rid)
            elif decision in CLOSING_DECISION_KINDS:
                stage = stage_of[rid]
                prev_head = head_of(stage)
                closed.add(rid)
                new_head = head_of(stage)
                if prev_head is not None and prev_head != new_head:
                    propagate_review(prev_head)
        elif e.kind == ENTRY_RULE_EVALUATION_RECORDED:
            rid = e.payload["result_id"]
            if rid not in stage_of:
                continue  # defensive: evaluation references an unknown result
            # A failed check on an active, blocking rule marks the target
            # result exactly as a substitution would: requiring review,
            # never a second, parallel notion of "blocked". Insufficient
            # evidence on a blocking rule blocks the same way a genuine
            # failure does — it never produces an artificial pass. Any
            # other combination (non-blocking force, or a satisfied /
            # not-applicable outcome) leaves validity untouched.
            if (
                e.payload["effective_force"] == FORCE_BLOQUEANTE
                and e.payload["outcome"] in BLOCKING_OUTCOME_KINDS
            ):
                validity[rid] = VALIDITY_REQUIERE_REVISION

    states: dict[str, tuple[str, str]] = {}
    for rid in order:
        val = validity[rid]
        if rid in discarded:
            selection = SELECTION_DESCARTADO
        elif rid not in closed:
            selection = SELECTION_EN_EXPLORACION
        elif rid == head_of(stage_of[rid]):
            # The current head: it feeds downstream only while it is valid.
            # If an upstream substitution left it needing review it is
            # 'aceptado' (accepted, but not the current choice) until the
            # Data Scientist reviews it. An optional deployment head is also
            # 'aceptado' until the Data Scientist attests the external
            # deployment: acceptance alone is the first close part, the
            # attestation is what makes it 'vigente'.
            if val != VALIDITY_VALIDO:
                selection = SELECTION_ACEPTADO
            elif is_optional_stage(stage_of[rid]) and rid not in attested:
                selection = SELECTION_ACEPTADO
            else:
                selection = SELECTION_VIGENTE
        else:
            selection = SELECTION_SUSTITUIDO
        states[rid] = (selection, val)
    return states


def _next_recommended_stage(
    results_by_stage: dict[str, list[ResultView]],
) -> str | None:
    """The next obligatory stage to work, or ``None`` when the obligatory
    core is complete.

    Optional stages are skipped: the router recommends them separately
    (see ``_optional_next_stage``) and never pushes into them, so the walk
    reads as complete once the terminal obligatory stage is current — a
    model evaluated but not deployed is a legitimate final state.
    """
    for stage in STAGES:
        if is_optional_stage(stage):
            continue
        stage_results = results_by_stage.get(stage, [])
        # A stage is closed for routing only when it has a current (vigente)
        # result. A head result awaiting review does not close the stage.
        closed = any(r.selection == SELECTION_VIGENTE for r in stage_results)
        if not closed:
            return stage
    return None


def _optional_next_stage(
    results_by_stage: dict[str, list[ResultView]],
) -> str | None:
    """An optional stage available to continue into, or ``None``.

    An optional stage becomes available once its immediate predecessor is
    current (for ``deploy`` that is a model closed with a definitive
    evaluated solution) and stays available until the optional stage itself
    is current. The router surfaces it as a recommendation without pushing:
    ``next_recommended_stage`` is already ``None`` at this point.
    """
    for stage in STAGES:
        if not is_optional_stage(stage):
            continue
        idx = stage_index(stage)
        predecessor = STAGES[idx - 1]
        predecessor_current = any(
            r.selection == SELECTION_VIGENTE
            for r in results_by_stage.get(predecessor, [])
        )
        already_current = any(
            r.selection == SELECTION_VIGENTE for r in results_by_stage.get(stage, [])
        )
        if predecessor_current and not already_current:
            return stage
    return None
