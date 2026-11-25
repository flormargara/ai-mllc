"""Invoking a stage's bound skill inside its engineered context.

These tests exercise the invocation mechanism with a fixture skill — the
mechanism this ticket delivers, driven end to end by a skill rather than
described in prose. They hold the skill/core protocol to its contract:

* A skill receives the engineered context and produces a **typed request**;
  the core registers it. A valid request lands as an ``ok`` mutation.
* A request the core refuses comes back as a ``recoverable`` rejection with
  the journal untouched.
* A skill's only lever is that typed request. It is handed no state root and
  no journal, so it cannot write ``.mllc/`` directly, skip a transition, or
  persist selection or validity. An attempt to reach past the protocol —
  by naming an operation the wrapper does not expose — is refused as an
  error, and canonical state is unchanged.

The engineered context the skill receives never names a journal path, so a
skill has no channel to canonical state except the request it returns.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from mllc_kiro.adapter import STATUS_ERROR, STATUS_OK, STATUS_RECOVERABLE, run
from mllc_kiro.invoke import invoke


def _journal_files(root: Path) -> list[str]:
    journal_dir = Path(root) / "journal"
    if not journal_dir.exists():
        return []
    return sorted(p.name for p in journal_dir.glob("*.json"))


# --- Fixture skills -------------------------------------------------------
#
# A skill is a callable that receives the engineered context and returns a
# typed request, or None. These fixtures stand in for the bound nuclear
# skills authored per stage; they exercise the mechanism, not the science.


def _framing_skill(context: dict[str, Any]) -> Optional[dict[str, Any]]:
    """A well-behaved skill: it reads the context and records a result."""
    # It aligns to the shared envelope contract it was handed, and records a
    # thin result through the typed request. It never touches .mllc/.
    assert "conclusion" in context["envelope_contract"]
    return {
        "operation": "record-result",
        "args": {
            "stage": context["stage"],
            "content": {"conclusion": f"framed {context['stage']}"},
            "expected_last_seq": context["last_seq"],
        },
    }


def _out_of_order_skill(context: dict[str, Any]) -> Optional[dict[str, Any]]:
    """A skill that asks for a transition the core will refuse."""
    return {
        "operation": "record-result",
        "args": {
            "stage": "model",  # predecessors never closed
            "content": {"conclusion": "premature"},
            "expected_last_seq": context["last_seq"],
        },
    }


def _direct_write_skill(context: dict[str, Any]) -> Optional[dict[str, Any]]:
    """A skill that tries to reach past the protocol to force state.

    It names an operation the wrapper does not expose — the kind of direct
    write (selecting a result as current) the core reserves to itself.
    """
    return {
        "operation": "select",
        "args": {"result_id": "result_forced", "selection": "vigente"},
    }


def _noop_skill(context: dict[str, Any]) -> Optional[dict[str, Any]]:
    """A skill that changed nothing."""
    return None


# --- Tests ----------------------------------------------------------------


def test_a_skill_drives_a_valid_operation(root: Path) -> None:
    run("initialize", {}, root=root)

    env = invoke("intake", _framing_skill, root=root)

    assert env["status"] == STATUS_OK
    assert env["invoked_stage"] == "intake"
    assert env["data"]["created"] is True
    # The core recorded the result the skill asked for.
    view = run("inspect", {}, root=root)["data"]
    assert len(view["results_by_stage"]["intake"]) == 1


def test_a_skill_request_the_core_refuses_is_recoverable_and_leaves_state_unchanged(
    root: Path,
) -> None:
    run("initialize", {}, root=root)
    before = _journal_files(root)

    env = invoke("model", _out_of_order_skill, root=root)

    assert env["status"] == STATUS_RECOVERABLE
    assert env["kind"] == "conflict"
    assert env["invoked_stage"] == "model"
    assert env["suggested_actions"]
    assert _journal_files(root) == before  # the journal is untouched


def test_a_skill_cannot_write_state_directly(root: Path) -> None:
    run("initialize", {}, root=root)
    before = _journal_files(root)

    env = invoke("intake", _direct_write_skill, root=root)

    # The operation the skill tried to name is not exposed; it is refused as
    # an error, and canonical state is unchanged.
    assert env["status"] == STATUS_ERROR
    assert env["invoked_stage"] == "intake"
    assert _journal_files(root) == before


def test_a_skill_that_changes_nothing_is_reported_as_no_change(root: Path) -> None:
    run("initialize", {}, root=root)
    before = _journal_files(root)

    env = invoke("intake", _noop_skill, root=root)

    assert env["status"] == STATUS_OK
    assert env["data"]["changed"] is False
    assert _journal_files(root) == before


def test_a_project_binding_override_is_honored_by_default(root: Path) -> None:
    # A Data Scientist's override lives beside the state root at
    # .kiro/mllc-bindings.json; compose-context picks it up without being
    # told, so the override actually takes effect at runtime.
    run("initialize", {}, root=root)
    kiro_dir = Path(root).parent / ".kiro"
    kiro_dir.mkdir(parents=True, exist_ok=True)
    (kiro_dir / "mllc-bindings.json").write_text(
        json.dumps(
            {
                "bindings": {
                    "intake": {
                        "capabilities": ["frame-initiative"],
                        "nuclear": "my-own-framing-skill",
                        "support": [],
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    env = run("compose-context", {"stage": "intake"}, root=root)
    assert env["status"] == STATUS_OK
    assert env["data"]["binding"]["nuclear"] == "my-own-framing-skill"


def test_compose_context_is_the_cores_context_for_the_kiro_paths(
    root: Path, capsys
) -> None:
    # The wrapper delegates: its context is exactly what the core composes
    # for Kiro's configuration directory and artifact root, plus only the
    # Kiro-native authority references.
    from mllc_core.cli import main as core_main

    run("initialize", {}, root=root)
    kiro_dir = Path(root).parent / ".kiro"
    kiro_dir.mkdir(parents=True, exist_ok=True)
    (kiro_dir / "mllc-bindings.json").write_text(
        json.dumps({"bindings": {"features": {"nuclear": "my-feature-skill"}}}),
        encoding="utf-8",
    )

    env = run("compose-context", {"stage": "features"}, root=root)
    assert env["status"] == STATUS_OK
    wrapper_context = dict(env["data"])
    authority_refs = wrapper_context.pop("authority_refs")
    assert authority_refs["stage_contract"] == ".kiro/steering/mllc-features.md"

    assert core_main(
        [
            "--root", str(root),
            "compose-context", "--stage", "features",
            "--config-dir", str(kiro_dir),
            "--artifact-root", "mllc-artifacts",
        ]
    ) == 0
    core_context = json.loads(capsys.readouterr().out)
    assert wrapper_context == core_context
    assert core_context["binding"]["nuclear"] == "my-feature-skill"
    assert core_context["artifact_location"]["stage_dir"] == "mllc-artifacts/features"


def test_a_stage_with_no_binding_is_recoverable(root: Path) -> None:
    run("initialize", {}, root=root)
    kiro_dir = Path(root).parent / ".kiro"
    kiro_dir.mkdir(parents=True, exist_ok=True)
    (kiro_dir / "mllc-bindings.json").write_text(
        json.dumps({"bindings": {}}), encoding="utf-8"
    )

    env = run("compose-context", {"stage": "intake"}, root=root)
    assert env["status"] == STATUS_RECOVERABLE
    assert env["kind"] == "validation_error"
    assert env["suggested_actions"]


def test_a_support_skill_is_handed_the_location_the_nuclear_skill_received(
    root: Path,
) -> None:
    # The propagation property: a nuclear skill takes the artifact location
    # from its engineered context and passes it to a support skill it
    # invokes. The support skill never chooses where to write; it writes
    # under the location it was handed.
    run("initialize", {}, root=root)

    handed_to_support: dict[str, Any] = {}

    def _support_skill(output_dir: str) -> None:
        # A verbatim support skill (e.g. athena-lake-explorer) is given an
        # output_dir; it does not invent one.
        handed_to_support["output_dir"] = output_dir

    def _nuclear_skill(context: dict[str, Any]) -> Optional[dict[str, Any]]:
        # It reads its stage_dir from the context and hands it down.
        _support_skill(context["artifact_location"]["stage_dir"])
        return {
            "operation": "record-result",
            "args": {
                "stage": context["stage"],
                "content": {"conclusion": "framed"},
                "expected_last_seq": context["last_seq"],
            },
        }

    env = invoke("intake", _nuclear_skill, root=root, artifact_root="runs")

    assert env["status"] == STATUS_OK
    # The support skill wrote under exactly the location the nuclear skill
    # received from the context — not one it chose.
    assert handed_to_support["output_dir"] == "runs/intake"


def test_the_engineered_context_carries_no_journal_path(root: Path) -> None:
    run("initialize", {}, root=root)
    captured: dict[str, Any] = {}

    def _capturing_skill(context: dict[str, Any]) -> None:
        captured.update(context)
        return None

    invoke("intake", _capturing_skill, root=root)

    # The skill was aligned by the context but handed no path to canonical
    # state: nothing in the composed context points at the .mllc/ root or
    # the journal, so the skill has no channel to write it directly.
    blob = json.dumps(captured)
    assert ".mllc" not in blob
    assert "journal" not in blob
    # It did receive the authority order, the envelope contract, and the
    # binding — everything it needs to align, and nothing it needs to keep
    # state.
    assert captured["authority_order"][0] == "effective_constitution"
    assert captured["binding"]["nuclear"]
    # It also received the artifact location to write under — a path the
    # framework assigned, never the .mllc/ state root.
    assert captured["artifact_location"]["stage_dir"] == "mllc-artifacts/intake"


def test_invoke_without_an_initiative_never_calls_the_skill(root: Path) -> None:
    calls: list[str] = []

    def _tracking_skill(context: dict[str, Any]) -> None:
        calls.append(context["stage"])
        return None

    # No initialize: composing the context fails, so there is nothing to
    # hand the skill.
    env = invoke("intake", _tracking_skill, root=root)

    assert env["status"] == STATUS_RECOVERABLE
    assert env["kind"] == "not_found"
    assert calls == []  # the skill was never invoked


def test_a_skill_can_evaluate_a_golden_rule_but_the_core_applies_the_force(
    root: Path, tmp_path: Path
) -> None:
    # A skill may choose and run a rule's verifier mechanism, but the core
    # resolves the force from the catalog and applies the effect. The skill
    # reports what it observed; it does not persist the block itself.
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        json.dumps(
            [
                {
                    "id": "integrity-gate",
                    "version": 1,
                    "default_force": "bloqueante",
                    "applicability": {"stage": "intake"},
                    "mechanism": "check_determinista",
                    "status": "active",
                }
            ]
        ),
        encoding="utf-8",
    )
    run("initialize", {}, root=root)
    # Record a result to evaluate against.
    seq = int(_journal_files(root)[-1].split("-", 1)[0])
    rec = run(
        "record-result",
        {"stage": "intake", "content": {"conclusion": "x"}, "expected_last_seq": seq},
        root=root,
    )
    result_id = rec["data"]["result_id"]

    def _verifier_skill(context: dict[str, Any]) -> dict[str, Any]:
        # The skill reports the outcome it observed; it names no force.
        return {
            "operation": "evaluate-golden-rule",
            "args": {
                "result_id": result_id,
                "rule_id": "integrity-gate",
                "rule_version": 1,
                "mechanism": "check_determinista",
                "outcome": "no_cumple",
                "applicability": {"stage": "intake"},
                "catalog_path": str(catalog),
                "expected_last_seq": int(_journal_files(root)[-1].split("-", 1)[0]),
            },
        }

    env = invoke("intake", _verifier_skill, root=root, catalog_path=str(catalog))

    assert env["status"] == STATUS_OK
    # The force is the catalog's, applied by the core.
    assert env["data"]["effective_force"] == "bloqueante"
    view = run("inspect", {}, root=root)["data"]
    assert result_id in view["blockers"]


def test_the_project_golden_rule_catalog_is_found_without_a_catalog_path(
    root: Path,
) -> None:
    # The catalog sits beside the binding configuration in .kiro/; both
    # compose-context and evaluate-golden-rule pick it up unprompted, and an
    # explicit catalog_path still wins.
    run("initialize", {}, root=root)
    kiro_dir = Path(root).parent / ".kiro"
    kiro_dir.mkdir(parents=True, exist_ok=True)
    (kiro_dir / "mllc-golden-rules.md").write_text(
        "## integrity-gate (v1)\n\n"
        "- fuerza: bloqueante\n- etapa: intake\n"
        "- mecanismo: check_determinista\n- estado: active\n\n"
        "Keep the intake honest.\n",
        encoding="utf-8",
    )

    env = run("compose-context", {"stage": "intake"}, root=root)
    assert env["status"] == STATUS_OK
    (rule,) = env["data"]["effective_golden_rules"]
    assert (rule["rule_id"], rule["effective_force"]) == ("integrity-gate", "bloqueante")
    assert rule["statement"] == "Keep the intake honest."

    seq = int(_journal_files(root)[-1].split("-", 1)[0])
    rec = run(
        "record-result",
        {"stage": "intake", "content": {"conclusion": "x"}, "expected_last_seq": seq},
        root=root,
    )
    seq = int(_journal_files(root)[-1].split("-", 1)[0])
    evaluated = run(
        "evaluate-golden-rule",
        {
            "result_id": rec["data"]["result_id"],
            "rule_id": "integrity-gate",
            "rule_version": 1,
            "mechanism": "check_determinista",
            "outcome": "cumple",
            "expected_last_seq": seq,
        },
        root=root,
    )
    assert evaluated["status"] == STATUS_OK, evaluated

    explicit = Path(root).parent / "explicit.md"
    explicit.write_text(
        "## other-rule (v1)\n\n- fuerza: alerta\n- etapa: intake\n"
        "- mecanismo: discusion\n- estado: active\n\nAnother.\n",
        encoding="utf-8",
    )
    env = run(
        "compose-context", {"stage": "intake", "catalog_path": str(explicit)}, root=root
    )
    assert [r["rule_id"] for r in env["data"]["effective_golden_rules"]] == ["other-rule"]
