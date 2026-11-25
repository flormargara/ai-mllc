"""Typed CLI over the deterministic core.

Every subcommand prints one JSON object to stdout: either the operation's
result, or a structured error (see ``errors.MllcCoreError.to_dict``) with
a non-zero exit code. This is the interface a thin adapter (e.g. the
Kiro `/mllc-*` commands) invokes; it never touches ``.mllc/`` directly.

The harness paths — the harness's configuration directory and the artifact
root — are flags a harness adapter passes on the subcommands that need
them (see ``harness.HarnessPaths``). The core never infers them from a
harness layout.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from mllc_core import config as project_config
from mllc_core.bindings import BindingCatalog
from mllc_core.errors import MllcCoreError
from mllc_core.golden_rules import GoldenRuleCatalog
from mllc_core.harness import DEFAULT_ARTIFACT_ROOT, HarnessPaths
from mllc_core.operations import Core
from mllc_core.version import current_version

DEFAULT_ROOT = ".mllc"


def _print_json(data: dict[str, Any]) -> None:
    print(json.dumps(data, indent=2, sort_keys=True))


def _load_json_arg(raw: str | None) -> dict[str, Any]:
    if raw is None:
        return {}
    return json.loads(raw)


def _harness_parent() -> argparse.ArgumentParser:
    """The harness-path flags, shared by every subcommand that needs them."""
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "--config-dir",
        default=None,
        help="the harness's project configuration directory; the binding "
        "configuration is read from mllc-bindings.json inside it (the "
        "reference bindings apply when it is absent) and the golden rule "
        "catalog from mllc-golden-rules.md",
    )
    parent.add_argument(
        "--artifact-root",
        default=DEFAULT_ARTIFACT_ROOT,
        help="root under which each stage's artifacts live, one "
        f"subdirectory per stage (default: {DEFAULT_ARTIFACT_ROOT})",
    )
    parent.add_argument(
        "--skills-dir",
        default=None,
        help="the directory the harness provisions skills into, one folder "
        "per skill with a SKILL.md; config commands check the skills a "
        "binding names against it",
    )
    return parent


def _harness_paths(args: argparse.Namespace) -> HarnessPaths:
    return HarnessPaths(
        config_dir=None if args.config_dir is None else Path(args.config_dir),
        artifact_root=args.artifact_root,
        skills_dir=None if args.skills_dir is None else Path(args.skills_dir),
        constitution_file=(
            None
            if getattr(args, "constitution_file", None) is None
            else Path(args.constitution_file)
        ),
    )


def _load_catalog(args: argparse.Namespace, core: Core) -> GoldenRuleCatalog:
    """The explicit ``--catalog-path``, else the catalog in the config dir."""
    path = args.catalog_path
    if path is None:
        path = core.harness.catalog_file()
    return GoldenRuleCatalog.load(path)


def _build_parser() -> argparse.ArgumentParser:
    harness = _harness_parent()
    parser = argparse.ArgumentParser(prog="mllc-core")
    parser.add_argument(
        "--version",
        action="version",
        version=f"mllc-core {current_version()}",
    )
    parser.add_argument(
        "--root",
        default=DEFAULT_ROOT,
        help="path to the .mllc/ state root (default: ./.mllc)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("initialize", help="create or retrieve the initiative")

    p_inspect = sub.add_parser(
        "inspect",
        help="recompute the compact view from the journal, or return one "
        "result complete (content and artifact references)",
    )
    target = p_inspect.add_mutually_exclusive_group()
    target.add_argument(
        "--stage",
        default=None,
        help="return the stage's current (vigente) result, complete",
    )
    target.add_argument(
        "--result-id",
        default=None,
        help="return that result, complete, whatever its selection",
    )

    p_context = sub.add_parser(
        "compose-context",
        parents=[harness],
        help="compose the engineered context for a stage: authority order, "
        "envelope contract, effective golden rules, the resolved binding, "
        "the stage's artifact location, and a narrow projection of the "
        "current state for a bound skill",
    )
    p_context.add_argument("--stage", required=True)
    p_context.add_argument(
        "--catalog-path",
        default=None,
        help="explicit golden rule catalog (markdown, or JSON for a .json "
        "file); wins over mllc-golden-rules.md in --config-dir. The core "
        "ships no rules of its own",
    )
    p_context.add_argument(
        "--binding-config-path",
        default=None,
        help="explicit binding configuration (JSON); wins over the one in "
        "--config-dir",
    )

    p_record = sub.add_parser(
        "record-result",
        parents=[harness],
        help="append a result envelope; files left unreferenced under the "
        "stage's artifact directory are registered for the nuclear skill, "
        "and the header keeps the effective binding",
    )
    p_record.add_argument("--stage", required=True)
    p_record.add_argument("--content", required=True, help="JSON object, opaque")
    p_record.add_argument("--depends-on", default="[]", help="JSON array of result ids")
    p_record.add_argument(
        "--artifact-refs",
        default="[]",
        help="JSON array of references, each an object with location, "
        "description, skill and an optional role",
    )
    p_record.add_argument(
        "--binding-config-path",
        default=None,
        help="explicit binding configuration (JSON); wins over the one in "
        "--config-dir",
    )
    p_record.add_argument("--rule-evaluations", default="[]", help="JSON array")
    p_record.add_argument("--expected-last-seq", required=True, type=int)
    p_record.add_argument("--idempotency-key", default=None)

    p_decide = sub.add_parser("decide", help="append a decision referencing a result")
    p_decide.add_argument("--result-id", required=True)
    p_decide.add_argument("--decision", required=True)
    p_decide.add_argument("--decided-by", required=True)
    p_decide.add_argument("--rationale", default=None)
    p_decide.add_argument("--expected-last-seq", required=True, type=int)
    p_decide.add_argument("--idempotency-key", default=None)

    p_rule = sub.add_parser(
        "evaluate-golden-rule",
        parents=[harness],
        help="validate a verifier result, resolve the effective force from "
        "the catalog, record it, and apply its effect",
    )
    p_rule.add_argument("--result-id", required=True)
    p_rule.add_argument("--rule-id", required=True)
    p_rule.add_argument("--rule-version", required=True, type=int)
    p_rule.add_argument("--mechanism", required=True)
    p_rule.add_argument("--outcome", required=True)
    p_rule.add_argument("--applicability", default="{}", help="JSON object")
    p_rule.add_argument("--evidence", default=None, help="JSON string or array")
    p_rule.add_argument(
        "--catalog-path",
        default=None,
        help="explicit golden rule catalog (markdown, or JSON for a .json "
        "file); wins over mllc-golden-rules.md in --config-dir. The core "
        "ships no rules of its own",
    )
    p_rule.add_argument("--expected-last-seq", required=True, type=int)
    p_rule.add_argument("--idempotency-key", default=None)

    sub.add_parser("migrate", help="run the migration seam (stub in this version)")

    p_config = sub.add_parser(
        "config",
        help="show, validate and change the project's configuration (binding, "
        "golden rule catalog, local constitution); never touches the journal",
    )
    config_sub = p_config.add_subparsers(dest="config_command", required=True)
    config_parent = argparse.ArgumentParser(add_help=False, parents=[harness])
    config_parent.add_argument(
        "--constitution-file",
        default=None,
        help="where the harness keeps the project's local constitution",
    )
    config_sub.add_parser(
        "show",
        parents=[config_parent],
        help="the effective binding, the golden rule catalog and the local "
        "constitution's location",
    )
    config_sub.add_parser(
        "validate",
        parents=[config_parent],
        help="check the binding's and the catalog's shape and that every "
        "bound skill exists in --skills-dir; lists every problem",
    )
    p_set = config_sub.add_parser(
        "set-binding",
        parents=[config_parent],
        help="change one stage's binding in mllc-bindings.json; rejects a "
        "skill that does not exist in --skills-dir and writes nothing then",
    )
    p_set.add_argument("--stage", required=True)
    p_set.add_argument("--nuclear", required=True, help="the stage's nuclear skill")
    p_set.add_argument(
        "--support",
        default=None,
        help="JSON array of support skills (default: keep the current ones)",
    )
    p_set.add_argument(
        "--capabilities",
        default=None,
        help="JSON array of capabilities (default: keep the current ones)",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    core = Core(Path(args.root))
    if hasattr(args, "config_dir"):
        core.harness = _harness_paths(args)

    try:
        if args.command == "initialize":
            result = core.initialize()
        elif args.command == "inspect":
            if args.stage is not None:
                result = core.inspect_stage(args.stage).to_dict()
            elif args.result_id is not None:
                result = core.inspect_result(args.result_id).to_dict()
            else:
                result = core.inspect().to_dict()
        elif args.command == "compose-context":
            core.catalog = _load_catalog(args, core)
            if args.binding_config_path is not None:
                core.bindings = BindingCatalog.load(args.binding_config_path)
            result = core.compose_context(args.stage).to_dict()
        elif args.command == "record-result":
            if args.binding_config_path is not None:
                core.bindings = BindingCatalog.load(args.binding_config_path)
            result = core.record_result(
                stage=args.stage,
                content=_load_json_arg(args.content),
                depends_on=tuple(_load_json_arg(args.depends_on) or []),
                artifact_refs=json.loads(args.artifact_refs),
                rule_evaluations=tuple(_load_json_arg(args.rule_evaluations) or []),
                expected_last_seq=args.expected_last_seq,
                idempotency_key=args.idempotency_key,
            )
        elif args.command == "decide":
            result = core.decide(
                result_id=args.result_id,
                decision=args.decision,
                decided_by=args.decided_by,
                rationale=args.rationale,
                expected_last_seq=args.expected_last_seq,
                idempotency_key=args.idempotency_key,
            )
        elif args.command == "evaluate-golden-rule":
            core.catalog = _load_catalog(args, core)
            result = core.evaluate_golden_rule(
                result_id=args.result_id,
                rule_id=args.rule_id,
                rule_version=args.rule_version,
                mechanism=args.mechanism,
                outcome=args.outcome,
                applicability=_load_json_arg(args.applicability),
                evidence=(
                    None if args.evidence is None else json.loads(args.evidence)
                ),
                expected_last_seq=args.expected_last_seq,
                idempotency_key=args.idempotency_key,
            )
        elif args.command == "migrate":
            result = core.migrate()
        elif args.command == "config":
            if args.config_command == "show":
                result = project_config.show(core.harness)
            elif args.config_command == "validate":
                result = project_config.validate(core.harness)
            else:
                result = project_config.set_binding(
                    core.harness,
                    args.stage,
                    args.nuclear,
                    support=_load_json_arg(args.support) if args.support else None,
                    capabilities=(
                        _load_json_arg(args.capabilities)
                        if args.capabilities
                        else None
                    ),
                )
        else:  # pragma: no cover - argparse enforces valid choices
            parser.error(f"unknown command {args.command!r}")
            return 2
    except MllcCoreError as exc:
        _print_json(exc.to_dict())
        return 1
    except json.JSONDecodeError as exc:
        _print_json({"error": "invalid_json", "message": str(exc)})
        return 1

    _print_json(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
