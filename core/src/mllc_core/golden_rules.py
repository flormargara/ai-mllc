"""The golden rule catalog and the verifier result contract.

A golden rule is an evolving Data Science, statistics, or ML practice
applicable to a stage and context. Its force — bloqueante, alerta, or
sugerencia — is catalog data, not something a verifier declares: a
verifier (a deterministic check, an attestation with evidence, or a
discussion) reports only what it observed, and the core is the sole
authority that resolves the effective force for a rule id and version
from the catalog. This module owns the catalog and the shape of a
verifier's result; ``operations.Core.evaluate_golden_rule`` owns
validating, recording, and applying the effect.

The catalog is project data, never core code: this module ships the
loaders and resolver, never any rule. The project's catalog is one markdown
file (see ``parse_catalog_markdown``); a JSON file is still accepted when
named explicitly. A ``status="draft"`` rule is
loadable and evaluable, but never enforceable — it can be checked and
discussed, but it never blocks, whatever its default force is.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from mllc_core.errors import NotFoundError, ValidationError
from mllc_core.schema import STAGES

# The three forces a golden rule may carry. Fixed semantics; only the
# catalog assigns which rule carries which force.
FORCE_BLOQUEANTE = "bloqueante"
FORCE_ALERTA = "alerta"
FORCE_SUGERENCIA = "sugerencia"
FORCE_KINDS: tuple[str, ...] = (FORCE_BLOQUEANTE, FORCE_ALERTA, FORCE_SUGERENCIA)

# The cheapest mechanism that preserves validity, in the order a rule
# author should prefer them: a deterministic check, an attestation with
# evidence, or a discussion.
MECHANISM_CHECK_DETERMINISTA = "check_determinista"
MECHANISM_ATESTACION = "atestacion"
MECHANISM_DISCUSION = "discusion"
MECHANISM_KINDS: tuple[str, ...] = (
    MECHANISM_CHECK_DETERMINISTA,
    MECHANISM_ATESTACION,
    MECHANISM_DISCUSION,
)

# A verifier's outcome for one evaluation. Insufficient evidence is a
# first-class outcome, not an error: a verifier that could not run, or
# whose output the core could not trust, is normalized to this outcome
# rather than silently passing.
OUTCOME_CUMPLE = "cumple"
OUTCOME_NO_CUMPLE = "no_cumple"
OUTCOME_NO_APLICA = "no_aplica"
OUTCOME_EVIDENCIA_INSUFICIENTE = "evidencia_insuficiente"
OUTCOME_KINDS: tuple[str, ...] = (
    OUTCOME_CUMPLE,
    OUTCOME_NO_CUMPLE,
    OUTCOME_NO_APLICA,
    OUTCOME_EVIDENCIA_INSUFICIENTE,
)

# Outcomes that, on an active rule whose effective force is bloqueante,
# prevent accepting the affected result. Insufficient evidence never
# produces an artificial pass.
BLOCKING_OUTCOME_KINDS: tuple[str, ...] = (
    OUTCOME_NO_CUMPLE,
    OUTCOME_EVIDENCIA_INSUFICIENTE,
)

# Catalog rule status. A draft rule is loadable and evaluable so it can be
# tried and discussed, but it never applies its default force: it can
# never block, whatever the outcome.
RULE_STATUS_DRAFT = "draft"
RULE_STATUS_ACTIVE = "active"
RULE_STATUS_KINDS: tuple[str, ...] = (RULE_STATUS_DRAFT, RULE_STATUS_ACTIVE)

# A verifier result's evidence reuses the same string-or-list shape as the
# result envelope's "evidence" field.
_EVIDENCE_FIELD = "evidence"

# Keys a verifier result may never carry: force is catalog-resolved, never
# verifier-declared, in either direction (escalation or de-escalation).
_FORBIDDEN_VERIFIER_KEYS: tuple[str, ...] = ("force", "fuerza", "effective_force")


def _is_list_of_str(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


@dataclass(frozen=True)
class GoldenRule:
    """One catalog entry: a rule's identity, version, and default force.

    ``applicability`` names where the rule applies (at minimum a stage;
    a capability or other context key is opaque catalog data the core
    does not interpret). ``mechanism`` is the cheapest mechanism that
    preserves validity for this rule: a deterministic check, an
    attestation with evidence, or a discussion. ``statement`` is the
    rule's prose, which travels in the stage context so the agent knows
    what the rule says, not only its id and force.
    """

    id: str
    version: int
    default_force: str
    applicability: dict[str, Any]
    mechanism: str
    status: str = RULE_STATUS_ACTIVE
    statement: str = ""

    def __post_init__(self) -> None:
        validate_rule_definition(self)


def validate_rule_definition(rule: GoldenRule) -> None:
    """Validate a catalog entry's shape. Raises ``ValidationError``."""
    if not rule.id or not isinstance(rule.id, str):
        raise ValidationError("a golden rule must have a non-empty string id")
    if not isinstance(rule.version, int) or rule.version < 1:
        raise ValidationError(
            f"golden rule {rule.id!r} version must be a positive integer",
            rule_id=rule.id,
        )
    if rule.default_force not in FORCE_KINDS:
        raise ValidationError(
            f"golden rule {rule.id!r} has an unknown default_force "
            f"{rule.default_force!r}; valid forces are {', '.join(FORCE_KINDS)}",
            rule_id=rule.id,
            valid_forces=list(FORCE_KINDS),
        )
    if rule.mechanism not in MECHANISM_KINDS:
        raise ValidationError(
            f"golden rule {rule.id!r} has an unknown mechanism "
            f"{rule.mechanism!r}; valid mechanisms are {', '.join(MECHANISM_KINDS)}",
            rule_id=rule.id,
            valid_mechanisms=list(MECHANISM_KINDS),
        )
    if rule.status not in RULE_STATUS_KINDS:
        raise ValidationError(
            f"golden rule {rule.id!r} has an unknown status {rule.status!r}; "
            f"valid statuses are {', '.join(RULE_STATUS_KINDS)}",
            rule_id=rule.id,
            valid_statuses=list(RULE_STATUS_KINDS),
        )
    if not isinstance(rule.applicability, dict):
        raise ValidationError(
            f"golden rule {rule.id!r} applicability must be a dict",
            rule_id=rule.id,
        )


def validate_verifier_result(payload: dict[str, Any]) -> None:
    """Validate the structural shape of a verifier's result.

    Raises ``ValidationError`` when ``mechanism``, ``outcome``, or
    ``evidence`` have the wrong shape, or when the payload attempts to
    carry a force under any of its known spellings — a verifier reports
    what it observed, never the force that applies to it, in either
    direction.
    """
    for key in _FORBIDDEN_VERIFIER_KEYS:
        if key in payload:
            raise ValidationError(
                f"a verifier result may not declare {key!r}; the effective "
                "force is resolved by the core from the catalog, never "
                "supplied by the verifier",
                field=key,
            )

    mechanism = payload.get("mechanism")
    if mechanism not in MECHANISM_KINDS:
        raise ValidationError(
            f"verifier result mechanism {mechanism!r} is not one of "
            f"{', '.join(MECHANISM_KINDS)}",
            field="mechanism",
            valid_mechanisms=list(MECHANISM_KINDS),
        )

    outcome = payload.get("outcome")
    if outcome not in OUTCOME_KINDS:
        raise ValidationError(
            f"verifier result outcome {outcome!r} is not one of "
            f"{', '.join(OUTCOME_KINDS)}",
            field="outcome",
            valid_outcomes=list(OUTCOME_KINDS),
        )

    if _EVIDENCE_FIELD in payload:
        evidence = payload[_EVIDENCE_FIELD]
        if not (isinstance(evidence, str) or _is_list_of_str(evidence)):
            raise ValidationError(
                "verifier result 'evidence' must be a string or a list of "
                "strings when present",
                field=_EVIDENCE_FIELD,
            )

    applicability = payload.get("applicability")
    if applicability is not None and not isinstance(applicability, dict):
        raise ValidationError(
            "verifier result 'applicability' must be a dict when present",
            field="applicability",
        )


@dataclass(frozen=True)
class GoldenRuleCatalog:
    """An in-memory catalog of golden rules, keyed by ``(id, version)``.

    The catalog is the sole source of truth for a rule's effective
    force: ``resolve_effective_force`` never reads a force from caller
    input, only from the rules it was constructed with.
    """

    rules: tuple[GoldenRule, ...] = field(default_factory=tuple)

    def _index(self) -> dict[tuple[str, int], GoldenRule]:
        return {(r.id, r.version): r for r in self.rules}

    def get_rule(self, rule_id: str, rule_version: int) -> GoldenRule | None:
        return self._index().get((rule_id, rule_version))

    def resolve_effective_force(self, rule_id: str, rule_version: int) -> tuple[str, GoldenRule]:
        """Resolve the effective force for a rule id and version.

        Returns ``(effective_force, rule)``. A draft rule resolves to
        ``sugerencia`` regardless of its ``default_force``: it is never
        enforceable until it is promoted to ``active`` in the catalog.
        Raises ``NotFoundError`` if no rule matches ``(rule_id,
        rule_version)`` in this catalog.
        """
        rule = self.get_rule(rule_id, rule_version)
        if rule is None:
            raise NotFoundError(
                f"no golden rule {rule_id!r} version {rule_version} in the "
                "catalog",
                rule_id=rule_id,
                rule_version=rule_version,
            )
        if rule.status == RULE_STATUS_DRAFT:
            return FORCE_SUGERENCIA, rule
        return rule.default_force, rule

    @staticmethod
    def empty() -> "GoldenRuleCatalog":
        return GoldenRuleCatalog(rules=())

    @staticmethod
    def from_dicts(rules: list[dict[str, Any]]) -> "GoldenRuleCatalog":
        """Build a catalog from a list of rule dicts (e.g. parsed JSON).

        Each dict is validated as it becomes a ``GoldenRule``; an unknown
        force, mechanism, or status raises ``ValidationError``.
        """
        built: list[GoldenRule] = []
        for raw in rules:
            if not isinstance(raw, dict):
                raise ValidationError("each catalog rule must be a JSON object")
            try:
                rule = GoldenRule(
                    id=raw["id"],
                    version=raw["version"],
                    default_force=raw["default_force"],
                    applicability=raw.get("applicability", {}),
                    mechanism=raw["mechanism"],
                    status=raw.get("status", RULE_STATUS_ACTIVE),
                    statement=raw.get("statement", ""),
                )
            except KeyError as exc:
                raise ValidationError(
                    f"catalog rule is missing required field {exc.args[0]!r}",
                    field=exc.args[0],
                ) from exc
            built.append(rule)
        return GoldenRuleCatalog(rules=tuple(built))

    @staticmethod
    def load(path: str | Path | None) -> "GoldenRuleCatalog":
        """Load a catalog from a file, or return an empty catalog.

        A ``.json`` file is a JSON array of rule objects, or an object with
        a top-level ``"rules"`` array; any other file is the markdown
        catalog (``parse_catalog_markdown``). A ``None`` path (no catalog
        supplied) yields an empty catalog: the core ships zero rules, the
        project supplies them. Raises ``ValidationError`` for the first
        problem found; ``load_with_problems`` reports them all.
        """
        catalog, problems = GoldenRuleCatalog.load_with_problems(path)
        if problems:
            raise problems[0]
        return catalog

    @staticmethod
    def load_with_problems(
        path: str | Path | None,
    ) -> "tuple[GoldenRuleCatalog, list[ValidationError]]":
        """Load a catalog, collecting every problem instead of stopping at the first.

        Returns the catalog of the sections that are sound and one
        ``ValidationError`` per invalid section, in file order (see
        ``collect_catalog_markdown``). A JSON catalog is all or nothing:
        its failure is the single problem, with an empty catalog. A
        missing file raises ``NotFoundError``, as in ``load``.
        """
        file_path = GoldenRuleCatalog._existing_path(path)
        if file_path is None:
            return GoldenRuleCatalog.empty(), []
        text = file_path.read_text(encoding="utf-8")
        if file_path.suffix.lower() != ".json":
            return collect_catalog_markdown(text)
        try:
            return GoldenRuleCatalog._from_json_text(text), []
        except ValidationError as exc:
            return GoldenRuleCatalog.empty(), [exc]

    @staticmethod
    def _existing_path(path: str | Path | None) -> Path | None:
        if path is None:
            return None
        file_path = Path(path)
        if not file_path.exists():
            raise NotFoundError(
                f"golden rule catalog not found at {file_path}", path=str(file_path)
            )
        return file_path

    @staticmethod
    def _from_json_text(text: str) -> "GoldenRuleCatalog":
        raw = json.loads(text)
        if isinstance(raw, dict):
            raw = raw.get("rules", [])
        if not isinstance(raw, list):
            raise ValidationError(
                "a golden rule catalog must be a JSON array of rules, or an "
                "object with a 'rules' array"
            )
        return GoldenRuleCatalog.from_dicts(raw)


# ---------------------------------------------------------------------------
# The markdown catalog
# ---------------------------------------------------------------------------
# Metadata keys of a section's ``- key: value`` list, in the project's
# language. All four are required.
_KEY_FORCE = "fuerza"
_KEY_STAGE = "etapa"
_KEY_MECHANISM = "mecanismo"
_KEY_STATUS = "estado"
_METADATA_KEYS: tuple[str, ...] = (_KEY_FORCE, _KEY_STAGE, _KEY_MECHANISM, _KEY_STATUS)

_HEADING = re.compile(r"^##(?!#)\s*(.*?)\s*$")
_VERSION = re.compile(r"^\(v(.*)\)$")
_METADATA_LINE = re.compile(r"^[-*]\s+([^:]+?)\s*:\s*(.*?)\s*$")


def _parse_header(heading: str) -> tuple[str, int]:
    """``<id> (v<version>)`` -> ``(id, version)``; names the rule on error."""
    parts = heading.split(None, 1)
    rule_id = parts[0] if parts else ""
    if not rule_id or rule_id.startswith("("):
        raise ValidationError(
            f"golden rule section {heading!r} has no id; the header must be "
            "'## <id> (v<version>)'",
            rule_id=heading,
        )
    version_match = _VERSION.match(parts[1].strip()) if len(parts) > 1 else None
    if version_match is None:
        raise ValidationError(
            f"golden rule {rule_id!r} header {heading!r} must be "
            "'## <id> (v<version>)'",
            rule_id=rule_id,
        )
    try:
        version = int(version_match.group(1))
    except ValueError:
        raise ValidationError(
            f"golden rule {rule_id!r} version {version_match.group(1)!r} "
            "must be a positive integer",
            rule_id=rule_id,
        ) from None
    if version < 1:
        raise ValidationError(
            f"golden rule {rule_id!r} version must be a positive integer, "
            f"got {version}",
            rule_id=rule_id,
        )
    return rule_id, version


def _parse_section(heading: str, body: list[str]) -> GoldenRule:
    rule_id, version = _parse_header(heading)

    # The metadata list opens the body; the first line that is not a list
    # item starts the statement.
    metadata: dict[str, str] = {}
    index = 0
    while index < len(body):
        line = body[index].strip()
        if not line:
            index += 1
            continue
        match = _METADATA_LINE.match(line)
        if match is None:
            break
        key, value = match.group(1).lower(), match.group(2)
        if key not in _METADATA_KEYS:
            raise ValidationError(
                f"golden rule {rule_id!r} has an unknown metadata key "
                f"{key!r}; valid keys are {', '.join(_METADATA_KEYS)}",
                rule_id=rule_id,
                valid_keys=list(_METADATA_KEYS),
            )
        if key in metadata:
            raise ValidationError(
                f"golden rule {rule_id!r} repeats the metadata key {key!r}",
                rule_id=rule_id,
            )
        metadata[key] = value
        index += 1

    missing = [key for key in _METADATA_KEYS if not metadata.get(key)]
    if missing:
        raise ValidationError(
            f"golden rule {rule_id!r} is missing metadata: {', '.join(missing)}",
            rule_id=rule_id,
            missing=missing,
        )
    stage = metadata[_KEY_STAGE]
    if stage not in STAGES:
        raise ValidationError(
            f"golden rule {rule_id!r} has an unknown stage {stage!r}; "
            f"valid stages are {', '.join(STAGES)}",
            rule_id=rule_id,
            valid_stages=list(STAGES),
        )
    statement = "\n".join(body[index:]).strip()
    if not statement:
        raise ValidationError(
            f"golden rule {rule_id!r} has no statement; write the rule in "
            "prose below its metadata",
            rule_id=rule_id,
        )
    # Force, mechanism and status are validated by the rule itself.
    return GoldenRule(
        id=rule_id,
        version=version,
        default_force=metadata[_KEY_FORCE],
        applicability={"stage": stage},
        mechanism=metadata[_KEY_MECHANISM],
        status=metadata[_KEY_STATUS],
        statement=statement,
    )


def parse_catalog_markdown(text: str) -> GoldenRuleCatalog:
    """Parse the markdown golden rule catalog; stdlib only.

    One section per rule::

        ## <id> (v<version>)

        - fuerza: bloqueante | alerta | sugerencia
        - etapa: <stage>
        - mecanismo: check_determinista | atestacion | discusion
        - estado: draft | active

        The statement, in prose, until the next ``##`` heading.

    Text before the first ``##`` heading (a title, an introduction) is
    ignored. Raises ``ValidationError`` for the first malformed section,
    with the rule id in the message and in ``details["rule_id"]``: an
    invalid force, mechanism, status or stage, a non-positive version,
    missing metadata or statement, or a repeated ``(id, version)``.
    ``collect_catalog_markdown`` reports every malformed section instead.
    """
    catalog, problems = collect_catalog_markdown(text)
    if problems:
        raise problems[0]
    return catalog


def collect_catalog_markdown(
    text: str,
) -> tuple[GoldenRuleCatalog, list[ValidationError]]:
    """Parse the markdown golden rule catalog, collecting every problem.

    Same format as ``parse_catalog_markdown``. Returns the catalog of the
    sound sections and one ``ValidationError`` per malformed section, in
    file order, each carrying the section's rule id in
    ``details["rule_id"]``. A section reports only its first problem; a
    repeated ``(id, version)`` is a problem of the repeating section, and
    the first section keeps its place in the catalog.
    """
    rules: list[GoldenRule] = []
    problems: list[ValidationError] = []
    seen: set[tuple[str, int]] = set()
    heading: str | None = None
    body: list[str] = []
    in_fence = False

    def flush() -> None:
        if heading is None:
            return
        try:
            rule = _parse_section(heading, body)
        except ValidationError as exc:
            problems.append(exc)
            return
        key = (rule.id, rule.version)
        if key in seen:
            problems.append(
                ValidationError(
                    f"golden rule {rule.id!r} version {rule.version} is defined "
                    "more than once",
                    rule_id=rule.id,
                )
            )
            return
        seen.add(key)
        rules.append(rule)

    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        match = None if in_fence else _HEADING.match(line)
        if match is not None:
            flush()
            heading, body = match.group(1), []
        elif heading is not None:
            body.append(line)
    flush()
    return GoldenRuleCatalog(rules=tuple(rules)), problems
