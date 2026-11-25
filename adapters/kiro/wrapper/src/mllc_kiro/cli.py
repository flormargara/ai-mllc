"""Command-line entry point for the thin Kiro wrapper.

Each subcommand mirrors one core logical operation and prints a single
envelope (see ``adapter.run``) as JSON. Exit code follows the envelope:
``ok`` and ``recoverable`` both exit 0 (a rejection is a normal turn in
the conversation, not a crash), while an unexpected ``error`` exits 2. A
caller branches on the envelope's ``status`` field, not the exit code.
"""

from __future__ import annotations

import argparse
from importlib.metadata import version as _installed_version
import json
import sys
from typing import Any

from mllc_kiro.adapter import STATUS_ERROR, STATUS_RECOVERABLE, run

DEFAULT_ROOT = ".mllc"


def _load_json_arg(raw: str | None) -> Any:
    if raw is None:
        return None
    return json.loads(raw)


def _build_parser() -> argparse.ArgumentParser:
    # The subcommand and argument surface mirrors the core CLI on purpose:
    # this wrapper offers the same operations under the same flags, so a
    # caller writes one invocation and the adapter only reshapes the reply.
    # A change to the core's argument surface is mirrored here by hand.
    parser = argparse.ArgumentParser(prog="mllc-kiro")
    parser.add_argument(
        "--version",
        action="version",
        version=f"mllc-kiro {_installed_version('mllc-kiro')}",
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
        help="compose the engineered context for a stage: authority order "
        "and references, envelope contract, effective golden rules, the "
        "resolved binding, and a narrow projection of the current state",
    )
    p_context.add_argument("--stage", required=True)
    p_context.add_argument(
        "--catalog-path",
        default=None,
        help="explicit golden rule catalog (markdown or .json); default: the one in .kiro/mllc-golden-rules.md",
    )
    p_context.add_argument(
        "--binding-config-path",
        default=None,
        help="path to the project's binding configuration (JSON); the "
        "reference defaults apply when omitted",
    )
    p_context.add_argument(
        "--artifact-root",
        default=None,
        help="root under which the stage's artifacts live; the "
        "harness-native default applies when omitted",
    )

    p_record = sub.add_parser("record-result", help="append a result envelope")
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
        help="path to the project's binding configuration (JSON); the "
        "project's .kiro/mllc-bindings.json, else the reference defaults, "
        "apply when omitted",
    )
    p_record.add_argument(
        "--artifact-root",
        default=None,
        help="root under which the stage's artifacts live; the "
        "harness-native default applies when omitted",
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
        help="record a verifier result; the core resolves the effective "
        "force from the catalog and applies it",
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
        help="explicit golden rule catalog (markdown or .json); default: the one in .kiro/mllc-golden-rules.md",
    )
    p_rule.add_argument("--expected-last-seq", required=True, type=int)
    p_rule.add_argument("--idempotency-key", default=None)

    sub.add_parser("migrate", help="run the migration seam (stub in this version)")

    return parser


def _args_for(command: str, ns: argparse.Namespace) -> dict[str, Any]:
    if command == "inspect":
        return {"stage": ns.stage, "result_id": ns.result_id}
    if command == "compose-context":
        return {
            "stage": ns.stage,
            "catalog_path": ns.catalog_path,
            "binding_config_path": ns.binding_config_path,
            "artifact_root": ns.artifact_root,
        }
    if command == "record-result":
        return {
            "stage": ns.stage,
            "content": _load_json_arg(ns.content),
            "depends_on": _load_json_arg(ns.depends_on),
            "artifact_refs": _load_json_arg(ns.artifact_refs),
            "rule_evaluations": _load_json_arg(ns.rule_evaluations),
            "expected_last_seq": ns.expected_last_seq,
            "idempotency_key": ns.idempotency_key,
            "binding_config_path": ns.binding_config_path,
            "artifact_root": ns.artifact_root,
        }
    if command == "decide":
        return {
            "result_id": ns.result_id,
            "decision": ns.decision,
            "decided_by": ns.decided_by,
            "rationale": ns.rationale,
            "expected_last_seq": ns.expected_last_seq,
            "idempotency_key": ns.idempotency_key,
        }
    if command == "evaluate-golden-rule":
        return {
            "result_id": ns.result_id,
            "rule_id": ns.rule_id,
            "rule_version": ns.rule_version,
            "mechanism": ns.mechanism,
            "outcome": ns.outcome,
            "applicability": _load_json_arg(ns.applicability),
            "evidence": None if ns.evidence is None else _load_json_arg(ns.evidence),
            "catalog_path": ns.catalog_path,
            "expected_last_seq": ns.expected_last_seq,
            "idempotency_key": ns.idempotency_key,
        }
    return {}


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    ns = parser.parse_args(argv)

    try:
        args = _args_for(ns.command, ns)
    except json.JSONDecodeError as exc:
        # Invalid JSON input is a recoverable caller mistake, not a crash.
        envelope = {
            "status": STATUS_RECOVERABLE,
            "operation": ns.command,
            "kind": "validation_error",
            "message": f"a JSON argument could not be parsed: {exc}",
            "details": {},
            "suggested_actions": ["Fix the malformed JSON argument and retry."],
        }
        print(json.dumps(envelope, indent=2, sort_keys=True))
        return 0

    envelope = run(ns.command, args, root=ns.root)
    print(json.dumps(envelope, indent=2, sort_keys=True))
    return 2 if envelope["status"] == STATUS_ERROR else 0


if __name__ == "__main__":
    sys.exit(main())
