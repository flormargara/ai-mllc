"""Thin wrapper over the deterministic core, for the Kiro surface.

This layer translates each core logical operation's invocation and its
response into one uniform envelope the conversation can act on. It adds
no state semantics of its own: it forwards arguments to the core and
reshapes what comes back.

Transitions, selection, validity, dependency wiring, and stage closure
all live in the core. This wrapper cannot perform any of them directly
and never writes canonical state itself. Its only mutating path is a
call into the core, so a rejection the core raises leaves the journal
untouched here too.

A structured core rejection becomes a ``recoverable`` envelope: it names
the cause and the next steps, it is never presented as success, and it
never carries a stack trace. An unexpected failure becomes an ``error``
envelope, also without a stack trace, and is likewise never success.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mllc_core.bindings import BindingCatalog
from mllc_core.errors import MllcCoreError
from mllc_core.golden_rules import GoldenRuleCatalog
from mllc_core.harness import HarnessPaths
from mllc_core.operations import Core

# The wrapper exposes exactly the core's logical operations, no more. It
# has no "close", "select", "set-selection", "set-validity", or
# "write-dependency" operation on purpose: closure, selection, validity,
# and dependency state are effects the core records or derives, never
# something this layer writes. ``compose-context`` is a read: it recomputes
# the engineered context for a stage and never mutates state.
OPERATIONS: tuple[str, ...] = (
    "initialize",
    "inspect",
    "compose-context",
    "record-result",
    "decide",
    "evaluate-golden-rule",
    "migrate",
)

STATUS_OK = "ok"
STATUS_RECOVERABLE = "recoverable"
STATUS_ERROR = "error"

# Next steps offered for each structured core rejection, keyed by the
# core's error code. These are conversational guidance, not state logic.
_SUGGESTED_ACTIONS: dict[str, tuple[str, ...]] = {
    "conflict": (
        "Run inspect to read the current last_seq and path, then retry with the matching --expected-last-seq.",
        "If a stage is out of order, close its predecessor first, or reference a result that has actually been recorded.",
    ),
    "validation_error": (
        "Correct the argument the message names, then retry.",
    ),
    "not_found": (
        "If no initiative exists in this .mllc/ root yet, run initialize (or /mllc-intake) first.",
        "If a stage or result was not found, run inspect to see each stage's results and their ids, then ask for one that exists.",
    ),
    "incompatible_schema": (
        "The journal was written by a newer core. Run migrate before mutating state.",
    ),
}
_DEFAULT_ACTIONS: tuple[str, ...] = (
    "Read the message, correct the input, and retry.",
)


def run(
    operation: str,
    args: dict[str, Any] | None = None,
    *,
    root: str | Path = ".mllc",
) -> dict[str, Any]:
    """Run one core operation and return a uniform envelope.

    ``operation`` must be one of ``OPERATIONS``. ``args`` carries the
    operation's parameters (the same ones the core method takes). The
    envelope's ``status`` is ``ok``, ``recoverable``, or ``error``; a
    caller decides what to do next by reading ``status``, not an exit
    code.
    """
    args = args or {}
    if operation not in OPERATIONS:
        return _error_envelope(
            operation,
            f"unknown operation {operation!r}; valid operations are {', '.join(OPERATIONS)}",
        )

    core = Core(Path(root))
    try:
        data = _dispatch(core, operation, args)
    except MllcCoreError as exc:
        return _recoverable_envelope(operation, exc)
    except Exception as exc:  # noqa: BLE001 - surface as structured error, never a raw trace
        return _error_envelope(operation, f"{type(exc).__name__}: {exc}")

    return {"status": STATUS_OK, "operation": operation, "data": data}


def _dispatch(core: Core, operation: str, args: dict[str, Any]) -> dict[str, Any]:
    if operation == "initialize":
        return core.initialize()
    if operation == "inspect":
        # One result, complete, on demand: a stage's current result or a
        # result by id. Without a target, the compact view.
        if args.get("stage") is not None:
            return core.inspect_stage(args["stage"]).to_dict()
        if args.get("result_id") is not None:
            return core.inspect_result(args["result_id"]).to_dict()
        return core.inspect().to_dict()
    if operation == "compose-context":
        return _compose_context(core, args)
    if operation == "record-result":
        # The core registers the stage's unreferenced outputs and stamps the
        # effective binding, both from the Kiro paths this layer passes.
        core.harness = _harness_paths(core, args)
        binding_config_path = args.get("binding_config_path")
        if binding_config_path is not None:
            core.bindings = BindingCatalog.load(binding_config_path)
        return core.record_result(
            stage=args["stage"],
            content=args.get("content") or {},
            depends_on=tuple(args.get("depends_on") or ()),
            artifact_refs=args.get("artifact_refs") or (),
            rule_evaluations=tuple(args.get("rule_evaluations") or ()),
            expected_last_seq=args["expected_last_seq"],
            idempotency_key=args.get("idempotency_key"),
        )
    if operation == "decide":
        return core.decide(
            result_id=args["result_id"],
            decision=args["decision"],
            decided_by=args["decided_by"],
            rationale=args.get("rationale"),
            expected_last_seq=args["expected_last_seq"],
            idempotency_key=args.get("idempotency_key"),
        )
    if operation == "evaluate-golden-rule":
        # The catalog is project data the caller points at; the core, not
        # this wrapper, resolves the effective force from it. Loading it
        # here keeps the wrapper thin: it forwards a path, it never carries
        # rules or forces of its own.
        core.harness = _harness_paths(core, args)
        core.catalog = _load_catalog(core, args)
        return core.evaluate_golden_rule(
            result_id=args["result_id"],
            rule_id=args["rule_id"],
            rule_version=args["rule_version"],
            mechanism=args["mechanism"],
            outcome=args["outcome"],
            applicability=args.get("applicability") or {},
            evidence=args.get("evidence"),
            expected_last_seq=args["expected_last_seq"],
            idempotency_key=args.get("idempotency_key"),
        )
    # operation == "migrate"
    return core.migrate()


# The Kiro-native locations of the authority artifacts the harness renders.
# The engineered context the core composes is the state-derived half; these
# references complete it with the constitution and the stage contract, which
# travel through Kiro's own context mechanism (steering and skill resources).
# Relative to the project root, so a skill is aligned to the authority
# without the core knowing any harness layout.
_STEERING_DIR = ".kiro/steering"
_SKILLS_DIR = ".kiro/skills"
# Kiro's project configuration directory, beside the state root. The
# project's binding configuration is seeded there by provisioning; the core
# reads it from the directory this adapter passes.
_CONFIG_DIR = ".kiro"

# The root under which a stage's artifacts live. Where an artifact lives is
# the framework's decision (the stage metacontract), so compose-context
# injects a location rather than letting a skill invent one. This is the
# Kiro adapter's layout choice, passed to the core so the core stays
# agnostic of it: project-root-relative like the authority references, and
# deliberately outside the ``.mllc/`` state root.
_ARTIFACTS_ROOT = "mllc-artifacts"


def _authority_refs(stage: str) -> dict[str, Any]:
    return {
        "effective_constitution": [
            f"{_STEERING_DIR}/mllc-constitution.md",
            f"{_STEERING_DIR}/mllc-constitution-local.md",
        ],
        "metacontract": f"{_STEERING_DIR}/mllc-metacontract.md",
        "stage_contract": f"{_STEERING_DIR}/mllc-{stage}.md",
        "operations_protocol": f"{_SKILLS_DIR}/mllc-operations/SKILL.md",
    }


def _harness_paths(core: Core, args: dict[str, Any]) -> HarnessPaths:
    """The Kiro paths handed to the core: the configuration directory beside
    the state root, and the artifact root (an explicit one wins)."""
    return HarnessPaths(
        config_dir=core.root.parent / _CONFIG_DIR,
        artifact_root=args.get("artifact_root") or _ARTIFACTS_ROOT,
    )


def _load_catalog(core: Core, args: dict[str, Any]) -> GoldenRuleCatalog:
    """The explicit ``catalog_path``, else the catalog in ``.kiro/``."""
    path = args.get("catalog_path")
    if path is None:
        path = core.harness.catalog_file()
    return GoldenRuleCatalog.load(path)


def _compose_context(core: Core, args: dict[str, Any]) -> dict[str, Any]:
    """Compose the full engineered context for a stage.

    The core composes it — authority order, envelope contract, effective
    golden rules, the current-state projection, the effective binding, and
    the stage's artifact location — from the Kiro paths this layer passes.
    This layer only completes it with the Kiro-native references to the
    constitution and the stage contract. The result is the context handed to
    the bound skill; it names no journal path and carries no propagation
    logic.

    The binding configuration defaults to the project's own
    ``.kiro/mllc-bindings.json`` beside the state root when present; an
    explicit ``binding_config_path`` still wins, and the reference defaults
    apply when neither exists.
    """
    stage = args["stage"]
    core.harness = _harness_paths(core, args)
    core.catalog = _load_catalog(core, args)
    binding_config_path = args.get("binding_config_path")
    if binding_config_path is not None:
        core.bindings = BindingCatalog.load(binding_config_path)
    context = core.compose_context(stage).to_dict()
    context["authority_refs"] = _authority_refs(stage)
    return context


def _recoverable_envelope(operation: str, exc: MllcCoreError) -> dict[str, Any]:
    payload = exc.to_dict()
    kind = payload["error"]
    return {
        "status": STATUS_RECOVERABLE,
        "operation": operation,
        "kind": kind,
        "message": payload["message"],
        "details": payload["details"],
        "suggested_actions": list(_SUGGESTED_ACTIONS.get(kind, _DEFAULT_ACTIONS)),
    }


def _error_envelope(operation: str, message: str) -> dict[str, Any]:
    return {"status": STATUS_ERROR, "operation": operation, "message": message}
