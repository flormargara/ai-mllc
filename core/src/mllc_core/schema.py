"""Canonical data shapes for journal entries, results, and decisions.

Schema versioning: every journal entry stamps ``schema_version``. Entries
are immutable, so a journal may hold entries of several versions; each one
is read according to the version it carries. An entry written with an
earlier version is upgraded to the current shape when it is read (see
``upgrade_artifact_refs``) and never rewritten on disk. ``migrate`` stays a
seam for a future rewrite (see ``operations.Core.migrate``).

Version history:

- 1 — artifact references were free-form: a path string or an object with
  ``path`` and an optional ``label``.
- 2 — an artifact reference is an object with ``location``,
  ``description``, ``skill``, an optional ``role`` and the core-stamped
  ``auto``; the result header also keeps the effective ``binding``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from mllc_core.errors import ValidationError

JOURNAL_SCHEMA_VERSION = 2

# Ordered stages. Order encodes the dependency chain that `record_result`
# enforces: a stage's result may only be recorded once its immediate
# predecessor's result is current (see `CLOSING_DECISION_KINDS`). The first
# six stages are the obligatory core, ending at the terminal `model` stage;
# `deploy` is the optional seventh, downstream of a definitive model close.
# The predecessor chain alone makes `deploy` reachable only
# after `model` is current, which encodes the mandatory model handoff.
STAGES: tuple[str, ...] = (
    "intake",
    "understand",
    "observe",
    "features",
    "dataset",
    "model",
    "deploy",
)

# The deployment stage identifier. Named `deploy` so the harness surface
# token `/mllc-deploy` and its rendered contract (`mllc-deploy.md`) line up
# with the stage without any adapter special-casing. The product prose
# calls it the deployment stage and its capability `desplegar`.
DEPLOY_STAGE = "deploy"

# Optional stages sit after the obligatory core: the router recommends them
# but never pushes into them, and the pipeline is "complete" once the last
# obligatory stage is current whether or not an optional stage ran. Today
# `deploy` is the only one.
OPTIONAL_STAGES: tuple[str, ...] = (DEPLOY_STAGE,)

# Decision kinds a Data Scientist may attribute to a result.
DECISION_KINDS: tuple[str, ...] = (
    "aceptar",
    "aceptar-condicionalmente",
    "devolver",
    "descartar",
    "seleccionar",
    "atestar",
    "revalidar",
)

# Decision kinds that close a stage and make its result the current head,
# unblocking its successor. "seleccionar" is the closing decision reserved
# for the terminal stage (model); "aceptar" and "aceptar-condicionalmente"
# close the first five and are also how the Data Scientist accepts the plan
# of the optional deployment stage. A closed result becomes `vigente`
# immediately for every stage except `deploy`, whose two-part close holds
# it at `aceptado` until it is attested (see `ATTEST_DECISION_KIND`).
CLOSING_DECISION_KINDS: tuple[str, ...] = (
    "aceptar",
    "aceptar-condicionalmente",
    "seleccionar",
)

# The decision that completes the deployment stage's two-part close. The
# agent authors the deployment artifacts and the Data Scientist accepts the
# plan (a closing decision → `aceptado`); the real deployment — running the
# productive DAGs, testing, cutover, approvals — happens outside the agent's
# power, so it is recorded as the Data Scientist's attestation, not agent
# evidence. Only this attestation promotes an accepted deployment result to
# `vigente`. It is not a closing decision: it acts on an already-accepted
# head, it never substitutes a prior head on its own.
ATTEST_DECISION_KIND = "atestar"

# The decision the Data Scientist uses to clear a "requiere revisión" mark
# on a result whose upstream was substituted, asserting it still holds
# despite the change. Clearing is always explicit: nothing lifts the mark
# on its own.
REVALIDATE_DECISION_KIND = "revalidar"

# Selection state: where a result sits in the choice at its decision point.
# A result moves through exploración, then either becomes the current
# choice ("vigente"), an accepted-but-not-current choice awaiting review
# ("aceptado"), a superseded earlier choice ("sustituido"), or is dropped
# ("descartado"). At most one "vigente" result per decision point feeds
# downstream.
SELECTION_EN_EXPLORACION = "en_exploracion"
SELECTION_ACEPTADO = "aceptado"
SELECTION_VIGENTE = "vigente"
SELECTION_SUSTITUIDO = "sustituido"
SELECTION_DESCARTADO = "descartado"

# Validity: whether a result may currently be trusted and used, or whether
# an upstream substitution left it needing the Data Scientist's review.
VALIDITY_VALIDO = "valido"
VALIDITY_REQUIERE_REVISION = "requiere_revision"

# Journal entry kinds.
ENTRY_INITIATIVE_CREATED = "initiative_created"
ENTRY_RESULT_RECORDED = "result_recorded"
ENTRY_DECISION_RECORDED = "decision_recorded"
ENTRY_RULE_EVALUATION_RECORDED = "rule_evaluation_recorded"

# ---------------------------------------------------------------------------
# The common result envelope
#
# Every stage records the same structured, versioned frontier, whatever
# skill produced the work. The core validates and registers this frontier;
# any other key in a result's ``content`` is the stage's opaque scientific
# payload, which the core carries verbatim and never schematizes field by
# field. Substituting the skill bound to a stage changes the payload, never
# this envelope or the operation's contract.
#
# The envelope is versioned with the journal: every recorded result stamps
# ``schema_version`` in its header (see ``ResultHeader``), so the envelope's
# shape evolves under the same version gate as the rest of canonical state.
#
# Every recognized field is OPTIONAL: a stage never invents a field, or an
# artifact, only to satisfy the contract. When a field is present it must
# have the right shape. The Data Scientist's attributed decision and the
# stage's references (artifacts by location, rule evaluations, upstream
# dependencies) complete the envelope through the header and a separate
# decision entry — they are not part of ``content``.

# Prose fields: a single string when present.
ENVELOPE_STRING_FIELDS: tuple[str, ...] = (
    "conclusion",
    "interpretation",
    "recommendation",
)
# List fields: a list of strings when present.
ENVELOPE_LIST_FIELDS: tuple[str, ...] = (
    "assumptions",
    "limitations",
    "unknowns",
)
# Fields that may be either a prose summary or a list of strings.
ENVELOPE_STRING_OR_LIST_FIELDS: tuple[str, ...] = ("evidence",)

# The full set of recognized envelope keys, in a stable order.
RESERVED_ENVELOPE_FIELDS: tuple[str, ...] = (
    ENVELOPE_STRING_FIELDS + ENVELOPE_STRING_OR_LIST_FIELDS + ENVELOPE_LIST_FIELDS
)


def _is_list_of_str(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def validate_envelope(content: dict[str, Any]) -> None:
    """Validate the common result envelope carried in ``content``.

    Raises ``ValidationError`` when a recognized field is present with the
    wrong shape. Never requires a field to be present, and never inspects
    unrecognized keys (the stage's opaque payload).
    """
    for key in ENVELOPE_STRING_FIELDS:
        if key in content and not isinstance(content[key], str):
            raise ValidationError(
                f"envelope field {key!r} must be a string when present",
                field=key,
            )
    for key in ENVELOPE_LIST_FIELDS:
        if key in content and not _is_list_of_str(content[key]):
            raise ValidationError(
                f"envelope field {key!r} must be a list of strings when present",
                field=key,
            )
    for key in ENVELOPE_STRING_OR_LIST_FIELDS:
        if key in content and not (
            isinstance(content[key], str) or _is_list_of_str(content[key])
        ):
            raise ValidationError(
                f"envelope field {key!r} must be a string or a list of strings "
                "when present",
                field=key,
            )


def envelope_projection(content: dict[str, Any]) -> dict[str, Any]:
    """The recognized envelope fields present in ``content``.

    This is the structured frontier the core registers, projected apart
    from the stage's opaque payload: only the reserved envelope fields are
    returned, so any other key (the payload, or internal bookkeeping) is
    left out.
    """
    return {k: content[k] for k in RESERVED_ENVELOPE_FIELDS if k in content}


# ---------------------------------------------------------------------------
# Artifact references
#
# Every output of a stage is registered as a reference of its result, so it
# is known where the information is and where it came from. A caller-declared
# reference carries:
#
# - ``location`` — where the output lives, free text (a project-relative
#   path, or any other location such as an object-store URI);
# - ``description`` — what the output is, readable by the Data Scientist and
#   the next stage;
# - ``skill`` — the skill that produced it;
# - ``role`` — optional, free text; no closed vocabulary.
#
# The core stamps ``auto`` on every reference it records: ``False`` for a
# declared one, ``True`` for one it registered on its own because a file
# under the stage's artifact directory was left unreferenced. An
# auto-registered reference has ``description`` ``None`` and names the
# stage's nuclear skill.

ARTIFACT_REF_REQUIRED_FIELDS: tuple[str, ...] = ("location", "description", "skill")
ARTIFACT_REF_OPTIONAL_FIELDS: tuple[str, ...] = ("role",)
ARTIFACT_REF_AUTO_FIELD = "auto"


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_artifact_refs(refs: Any) -> tuple[dict[str, Any], ...]:
    """Validate caller-declared references and return them stamped
    ``auto: False``.

    Raises ``ValidationError`` for anything that is not a list of objects
    with a non-empty ``location``, ``description`` and ``skill``, an optional
    text ``role``, and no other key.
    """
    if not isinstance(refs, (list, tuple)):
        raise ValidationError("artifact_refs must be a list of reference objects")
    allowed = ARTIFACT_REF_REQUIRED_FIELDS + ARTIFACT_REF_OPTIONAL_FIELDS
    validated: list[dict[str, Any]] = []
    for index, ref in enumerate(refs):
        if not isinstance(ref, dict):
            raise ValidationError(
                "an artifact reference must be an object with location, "
                "description and skill",
                index=index,
                required_fields=list(ARTIFACT_REF_REQUIRED_FIELDS),
            )
        unknown = sorted(k for k in ref if k not in allowed)
        if unknown:
            raise ValidationError(
                f"artifact reference has unknown fields {unknown}",
                index=index,
                unknown_fields=unknown,
                allowed_fields=list(allowed),
            )
        for key in ARTIFACT_REF_REQUIRED_FIELDS:
            if not _is_text(ref.get(key)):
                raise ValidationError(
                    f"artifact reference field {key!r} is required and must be "
                    "non-empty text",
                    index=index,
                    field=key,
                )
        if "role" in ref and not isinstance(ref["role"], str):
            raise ValidationError(
                "artifact reference field 'role' must be text when present",
                index=index,
                field="role",
            )
        validated.append({**ref, ARTIFACT_REF_AUTO_FIELD: False})
    return tuple(validated)


def auto_artifact_ref(location: str, skill: str) -> dict[str, Any]:
    """A reference the core registers for an unreferenced stage output."""
    return {
        "location": location,
        "description": None,
        "skill": skill,
        ARTIFACT_REF_AUTO_FIELD: True,
    }


def upgrade_artifact_refs(refs: Any, schema_version: int) -> tuple[Any, ...]:
    """The references of a recorded result, in the current shape.

    A version-1 reference — a path string, or an object with ``path`` and an
    optional ``label`` — becomes a declared reference whose ``description``
    is the label (or ``None``) and whose ``skill`` is ``None``, since version
    1 did not record it. Anything else a version-1 result carried is passed
    through untouched. References of the current version are returned as
    recorded.
    """
    refs = tuple(refs or ())
    if schema_version >= 2:
        return refs
    upgraded: list[Any] = []
    for ref in refs:
        if isinstance(ref, str) and ref.strip():
            location, label = ref, None
        elif isinstance(ref, dict) and _is_text(ref.get("path")):
            location, label = ref["path"], ref.get("label")
        else:
            upgraded.append(ref)
            continue
        upgraded.append(
            {
                "location": location,
                "description": label.strip() if _is_text(label) else None,
                "skill": None,
                ARTIFACT_REF_AUTO_FIELD: False,
            }
        )
    return tuple(upgraded)


def is_valid_stage(stage: str) -> bool:
    return stage in STAGES


def is_optional_stage(stage: str) -> bool:
    """Whether a stage is optional — recommended but never pushed into, and
    outside the obligatory spine the router walks (today only ``deploy``)."""
    return stage in OPTIONAL_STAGES


def next_stage_after(stage: str) -> str | None:
    idx = STAGES.index(stage)
    if idx + 1 < len(STAGES):
        return STAGES[idx + 1]
    return None


def stage_index(stage: str) -> int:
    return STAGES.index(stage)


@dataclass(frozen=True)
class ResultHeader:
    """Structural header of a result envelope, validated by the core.

    ``depends_on`` names the exact upstream result ids this result
    consumed; it is not inferred, it is declared by the caller and
    recorded verbatim. ``binding`` is the effective binding the core
    resolved for the stage when the result was recorded (nuclear and
    support skills); results of schema version 1 carry none.
    """

    result_id: str
    initiative_id: str
    stage: str
    schema_version: int
    depends_on: tuple[str, ...] = field(default_factory=tuple)
    artifact_refs: tuple[dict[str, Any], ...] = field(default_factory=tuple)
    rule_evaluations: tuple[dict[str, Any], ...] = field(default_factory=tuple)
    binding: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "result_id": self.result_id,
            "initiative_id": self.initiative_id,
            "stage": self.stage,
            "schema_version": self.schema_version,
            "depends_on": list(self.depends_on),
            "artifact_refs": list(self.artifact_refs),
            "rule_evaluations": list(self.rule_evaluations),
            "binding": self.binding,
        }

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "ResultHeader":
        schema_version = data["schema_version"]
        return ResultHeader(
            result_id=data["result_id"],
            initiative_id=data["initiative_id"],
            stage=data["stage"],
            schema_version=schema_version,
            depends_on=tuple(data.get("depends_on", [])),
            artifact_refs=upgrade_artifact_refs(
                data.get("artifact_refs", []), schema_version
            ),
            rule_evaluations=tuple(data.get("rule_evaluations", [])),
            binding=data.get("binding"),
        )
