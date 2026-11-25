"""The mutation frontier, seen from the adapter.

These tests hold the adapter to its contract: it may only ask the core
to mutate state, so it cannot skip a transition and cannot write
selection, validity, dependencies, or a stage closure into .mllc/ on its
own. When the core rejects a request, the adapter reports it as a
recoverable action without a stack trace and without pretending it
succeeded, and the journal stays exactly as it was.
"""

from __future__ import annotations

import json
from pathlib import Path

from mllc_core.errors import (
    ConflictError,
    IncompatibleSchemaError,
    NotFoundError,
    ValidationError,
)
from mllc_kiro.adapter import (
    OPERATIONS,
    STATUS_ERROR,
    STATUS_OK,
    STATUS_RECOVERABLE,
    run,
)


def _journal_files(root: Path) -> list[str]:
    journal_dir = Path(root) / "journal"
    if not journal_dir.exists():
        return []
    return sorted(p.name for p in journal_dir.glob("*.json"))


def _last_seq(root: Path) -> int:
    files = _journal_files(root)
    if not files:
        return 0
    return int(files[-1].split("-", 1)[0])


def test_initialize_delegates_to_the_real_core(root: Path) -> None:
    env = run("initialize", {}, root=root)
    assert env["status"] == STATUS_OK
    assert env["data"]["created"] is True
    # The real core wrote the initiative entry; the adapter did not.
    assert any("initiative_created" in name for name in _journal_files(root))


def test_adapter_cannot_skip_a_transition(root: Path) -> None:
    run("initialize", {}, root=root)
    before = _journal_files(root)
    seq = _last_seq(root)

    # model is the last stage; its predecessors were never closed.
    env = run(
        "record-result",
        {"stage": "model", "content": {"conclusion": "x"}, "expected_last_seq": seq},
        root=root,
    )

    assert env["status"] == STATUS_RECOVERABLE
    assert env["kind"] == "conflict"
    assert env["suggested_actions"]
    assert _journal_files(root) == before  # journal untouched


def test_adapter_cannot_write_a_dependency_the_core_rejects(root: Path) -> None:
    # A rejected record-result writes nothing at all — including the
    # dependency edge it declared. The adapter has no way to land a
    # dependency in .mllc/ except by a result the core actually accepts.
    run("initialize", {}, root=root)
    before = _journal_files(root)
    seq = _last_seq(root)

    env = run(
        "record-result",
        {
            "stage": "dataset",  # predecessor (features) never closed
            "content": {"conclusion": "x"},
            "depends_on": ["result_fabricated_upstream"],
            "expected_last_seq": seq,
        },
        root=root,
    )

    assert env["status"] == STATUS_RECOVERABLE
    assert env["kind"] == "conflict"
    assert _journal_files(root) == before  # the declared dependency never landed


def test_adapter_cannot_close_a_result_the_core_never_recorded(root: Path) -> None:
    run("initialize", {}, root=root)
    before = _journal_files(root)
    seq = _last_seq(root)

    env = run(
        "decide",
        {
            "result_id": "result_ghost",
            "decision": "aceptar",
            "decided_by": "data_scientist",
            "expected_last_seq": seq,
        },
        root=root,
    )

    assert env["status"] == STATUS_RECOVERABLE
    assert env["kind"] == "conflict"
    assert _journal_files(root) == before  # no closure was written


def test_recoverable_rejection_is_not_success_and_carries_no_stack_trace(root: Path) -> None:
    run("initialize", {}, root=root)
    seq = _last_seq(root)
    env = run(
        "record-result",
        {"stage": "model", "content": {}, "expected_last_seq": seq},
        root=root,
    )

    assert env["status"] != STATUS_OK
    assert env["status"] == STATUS_RECOVERABLE
    assert env["message"] and env["kind"] and env["suggested_actions"]
    blob = json.dumps(env)
    assert "Traceback" not in blob and "traceback" not in blob.lower()


def test_adapter_exposes_only_the_core_logical_operations(root: Path) -> None:
    assert set(OPERATIONS) == {
        "initialize",
        "inspect",
        "compose-context",
        "record-result",
        "decide",
        "evaluate-golden-rule",
        "migrate",
    }
    forbidden = {"close", "select", "set-selection", "set-validity", "write-dependency", "set-vigente"}
    assert forbidden.isdisjoint(set(OPERATIONS))

    # An operation the wrapper does not expose is refused, never invented.
    env = run("select", {"result_id": "x"}, root=root)
    assert env["status"] == STATUS_ERROR
    assert _journal_files(root) == []  # nothing was created


def test_selection_and_validity_are_derived_by_the_core_not_written_by_the_adapter(root: Path) -> None:
    run("initialize", {}, root=root)
    seq = _last_seq(root)

    # Try to smuggle selection/validity through the opaque content field.
    env = run(
        "record-result",
        {
            "stage": "intake",
            "content": {"selection": "vigente", "validity": "valido", "conclusion": "x"},
            "expected_last_seq": seq,
        },
        root=root,
    )
    assert env["status"] == STATUS_OK

    view = run("inspect", {}, root=root)["data"]
    intake = view["results_by_stage"]["intake"][0]
    # The smuggled values are ignored: with no decision recorded, the core
    # derives the selection as still-in-exploration regardless of content.
    assert intake["selection"] == "en_exploracion"
    assert intake["validity"] == "valido"


def test_suggested_actions_track_the_core_error_vocabulary() -> None:
    # The recoverable guidance is keyed on the core's error codes. If the
    # core renames or adds a code, this map must move with it rather than
    # silently degrade to the default guidance.
    from mllc_kiro import adapter

    assert set(adapter._SUGGESTED_ACTIONS) == {
        ConflictError.code,
        ValidationError.code,
        NotFoundError.code,
        IncompatibleSchemaError.code,
    }


def _record_and_close(root: Path, stage: str, decision: str, depends_on: list[str]) -> str:
    seq = _last_seq(root)
    rec = run(
        "record-result",
        {
            "stage": stage,
            "content": {"conclusion": f"fixture {stage}"},
            "depends_on": depends_on,
            "expected_last_seq": seq,
        },
        root=root,
    )
    assert rec["status"] == STATUS_OK, rec
    result_id = rec["data"]["result_id"]

    seq = _last_seq(root)
    dec = run(
        "decide",
        {
            "result_id": result_id,
            "decision": decision,
            "decided_by": "data_scientist",
            "expected_last_seq": seq,
        },
        root=root,
    )
    assert dec["status"] == STATUS_OK, dec
    return result_id


def test_full_journey_through_the_adapter_reaches_a_selected_solution(root: Path) -> None:
    # The walking-skeleton walk, driven end to end through the adapter:
    # intake -> understand -> observe -> features -> dataset each close on
    # acceptance, and model closes on selection. This is the reproducible
    # counterpart to the interactive black-box acceptance.
    assert run("initialize", {}, root=root)["status"] == STATUS_OK

    prev: list[str] = []
    for stage in ("intake", "understand", "observe", "features", "dataset"):
        result_id = _record_and_close(root, stage, "aceptar", prev)
        prev = [result_id]

    _record_and_close(root, "model", "seleccionar", prev)

    view = run("inspect", {}, root=root)["data"]
    assert view["next_recommended_stage"] is None
    assert len(view["current_path"]) == 6
    assert view["results_by_stage"]["model"][0]["selection"] == "vigente"


def _walk_to_selected_model(root: Path) -> str:
    """Drive the walking skeleton through the adapter to a Modeling close
    with a selected solution. Returns the current `model` result id — the
    model handoff deployment depends on."""
    assert run("initialize", {}, root=root)["status"] == STATUS_OK
    prev: list[str] = []
    for stage in ("intake", "understand", "observe", "features", "dataset"):
        prev = [_record_and_close(root, stage, "aceptar", prev)]
    return _record_and_close(root, "model", "seleccionar", prev)


def _selection_of(view: dict, result_id: str) -> str | None:
    for results in view["results_by_stage"].values():
        for result in results:
            if result["result_id"] == result_id:
                return result["selection"]
    return None


def test_optional_deploy_continuation_closes_in_two_parts_by_attestation(root: Path) -> None:
    # The walking skeleton's terminal stays at Modeling; this is the optional
    # downstream continuation of ADR-0005, driven end to end through the
    # adapter the same black-box way: /mllc-deploy authors a plan, the Data
    # Scientist accepts it, then attests the external deployment. The external
    # terminal step (running the productive DAGs, cutover, approvals) lives
    # outside the agent's power, so it is mocked here — stood in by the Data
    # Scientist's attestation, never executed by the agent.
    model_id = _walk_to_selected_model(root)

    # Modeling's terminal is intact and nothing is pushed; deployment is only
    # offered as the optional next step.
    view = run("inspect", {}, root=root)["data"]
    assert view["next_recommended_stage"] is None
    assert view["optional_next_stage"] == "deploy"
    assert len(view["current_path"]) == 6
    assert _selection_of(view, model_id) == "vigente"

    seq_before_continuation = _last_seq(root)

    # /mllc-deploy is reachable now that a model is selected: author the
    # deployment plan/artifacts as a new result depending on the model.
    rec = run(
        "record-result",
        {
            "stage": "deploy",
            "content": {"conclusion": "deployment plan for the selected solution"},
            "depends_on": [model_id],
            "expected_last_seq": seq_before_continuation,
        },
        root=root,
    )
    assert rec["status"] == STATUS_OK, rec
    deploy_id = rec["data"]["result_id"]

    # Part one — accept the plan. Acceptance alone does not make it current:
    # the external deployment is not yet confirmed.
    acc = run(
        "decide",
        {
            "result_id": deploy_id,
            "decision": "aceptar",
            "decided_by": "data_scientist",
            "expected_last_seq": _last_seq(root),
        },
        root=root,
    )
    assert acc["status"] == STATUS_OK, acc
    view = run("inspect", {}, root=root)["data"]
    assert _selection_of(view, deploy_id) == "aceptado"
    # The attestation is still owed, so deployment stays the optional next
    # step and Modeling's terminal is still not pushed.
    assert view["next_recommended_stage"] is None
    assert view["optional_next_stage"] == "deploy"

    # Part two — the Data Scientist attests the external deployment happened
    # (the mocked terminal step). Attestation promotes it to current.
    att = run(
        "decide",
        {
            "result_id": deploy_id,
            "decision": "atestar",
            "decided_by": "data_scientist",
            "expected_last_seq": _last_seq(root),
        },
        root=root,
    )
    assert att["status"] == STATUS_OK, att
    view = run("inspect", {}, root=root)["data"]
    # Reuses the existing selection states — `aceptado` then `vigente` — so no
    # new state is introduced for the continuation.
    assert _selection_of(view, deploy_id) == "vigente"
    # The optional continuation is complete: nothing is pushed and nothing
    # further is offered.
    assert view["next_recommended_stage"] is None
    assert view["optional_next_stage"] is None
    # Modeling's close is untouched by the downstream continuation.
    assert _selection_of(view, model_id) == "vigente"

    # The continuation persisted under .mllc/ as a new revision (one more
    # result plus two decisions), on top of — not replacing — the cumulative
    # model. The adapter wrote nothing itself; every entry came through the core.
    assert _last_seq(root) == seq_before_continuation + 3
    assert len(view["results_by_stage"]["deploy"]) == 1


def test_deploy_is_unreachable_without_a_selected_model_handoff(root: Path) -> None:
    # The handoff prerequisite, verified at the adapter boundary: a Modeling
    # close with no selected solution (`descartar`) produces no current model,
    # so deployment is neither offered nor recordable.
    assert run("initialize", {}, root=root)["status"] == STATUS_OK
    prev: list[str] = []
    for stage in ("intake", "understand", "observe", "features", "dataset"):
        prev = [_record_and_close(root, stage, "aceptar", prev)]
    _record_and_close(root, "model", "descartar", prev)

    # No model handoff: the router does not offer deployment as an option.
    view = run("inspect", {}, root=root)["data"]
    assert view["optional_next_stage"] is None

    # And an attempt to author a deployment anyway is rejected as recoverable,
    # landing nothing in the journal — the adapter cannot bypass the handoff.
    before = _journal_files(root)
    env = run(
        "record-result",
        {
            "stage": "deploy",
            "content": {"conclusion": "d"},
            "expected_last_seq": _last_seq(root),
        },
        root=root,
    )
    assert env["status"] == STATUS_RECOVERABLE
    assert env["kind"] == "conflict"
    assert env["suggested_actions"]
    assert _journal_files(root) == before  # the attempt landed nothing



def _write_catalog(root: Path, rules: list[dict]) -> Path:
    catalog_path = Path(root).parent / "catalog.json"
    catalog_path.write_text(json.dumps(rules), encoding="utf-8")
    return catalog_path


def test_adapter_records_a_golden_rule_evaluation_with_the_catalog_force(root: Path) -> None:
    # The effective force is the catalog's, resolved by the core. The
    # wrapper only forwards the path; it never carries or picks a force.
    catalog = _write_catalog(
        root,
        [
            {
                "id": "integrity-gate",
                "version": 1,
                "default_force": "bloqueante",
                "applicability": {"stage": "intake"},
                "mechanism": "check_determinista",
                "status": "active",
            }
        ],
    )
    run("initialize", {}, root=root)
    seq = _last_seq(root)
    rec = run(
        "record-result",
        {"stage": "intake", "content": {"conclusion": "x"}, "expected_last_seq": seq},
        root=root,
    )
    result_id = rec["data"]["result_id"]

    seq = _last_seq(root)
    env = run(
        "evaluate-golden-rule",
        {
            "result_id": result_id,
            "rule_id": "integrity-gate",
            "rule_version": 1,
            "mechanism": "check_determinista",
            "outcome": "no_cumple",
            "applicability": {"stage": "intake"},
            "evidence": ["grain not unique"],
            "catalog_path": str(catalog),
            "expected_last_seq": seq,
        },
        root=root,
    )
    assert env["status"] == STATUS_OK
    assert env["data"]["effective_force"] == "bloqueante"

    # The failed blocking rule now blocks closing the stage, surfaced as a
    # recoverable rejection with the journal untouched.
    view = run("inspect", {}, root=root)["data"]
    assert result_id in view["blockers"]
    seq = _last_seq(root)
    before = _journal_files(root)
    dec = run(
        "decide",
        {
            "result_id": result_id,
            "decision": "aceptar",
            "decided_by": "data_scientist",
            "expected_last_seq": seq,
        },
        root=root,
    )
    assert dec["status"] == STATUS_RECOVERABLE
    assert dec["kind"] == "conflict"
    assert _journal_files(root) == before


def test_adapter_cannot_invent_a_force_through_a_golden_rule_evaluation(root: Path) -> None:
    # The wrapper exposes no force channel: its typed argument surface has
    # no force parameter, so a caller cannot express one. Even a stray
    # force in the args mapping is dropped, and the recorded force is the
    # catalog's — never the caller's.
    catalog = _write_catalog(
        root,
        [
            {
                "id": "soft-rule",
                "version": 1,
                "default_force": "sugerencia",
                "applicability": {"stage": "intake"},
                "mechanism": "check_determinista",
                "status": "active",
            }
        ],
    )
    run("initialize", {}, root=root)
    seq = _last_seq(root)
    rec = run(
        "record-result",
        {"stage": "intake", "content": {"conclusion": "x"}, "expected_last_seq": seq},
        root=root,
    )
    result_id = rec["data"]["result_id"]

    seq = _last_seq(root)
    env = run(
        "evaluate-golden-rule",
        {
            "result_id": result_id,
            "rule_id": "soft-rule",
            "rule_version": 1,
            "mechanism": "check_determinista",
            "outcome": "no_cumple",
            "applicability": {"stage": "intake"},
            "force": "bloqueante",  # ignored: the wrapper has no force channel
            "catalog_path": str(catalog),
            "expected_last_seq": seq,
        },
        root=root,
    )
    assert env["status"] == STATUS_OK
    # The catalog's own force applies; the smuggled "bloqueante" is dropped.
    assert env["data"]["effective_force"] == "sugerencia"

    # A suggestion never blocks, so the stage still closes.
    seq = _last_seq(root)
    dec = run(
        "decide",
        {
            "result_id": result_id,
            "decision": "aceptar",
            "decided_by": "data_scientist",
            "expected_last_seq": seq,
        },
        root=root,
    )
    assert dec["status"] == STATUS_OK


def test_record_result_registers_outputs_with_the_kiro_project_binding(root: Path) -> None:
    # The project's binding lives in .kiro/ beside the state root and the
    # stage's outputs under mllc-artifacts/<stage>/; the adapter hands both
    # to the core, so an unreferenced output is attributed to the project's
    # nuclear skill and the header keeps that binding.
    project = root.parent
    (project / ".kiro").mkdir()
    (project / ".kiro" / "mllc-bindings.json").write_text(
        json.dumps({"bindings": {"intake": {"nuclear": "mi-encuadre", "support": ["apoyo"]}}}),
        encoding="utf-8",
    )
    (project / "mllc-artifacts" / "intake").mkdir(parents=True)
    (project / "mllc-artifacts" / "intake" / "brief.md").write_text("# Brief\n", encoding="utf-8")
    (project / "mllc-artifacts" / "intake" / "notas.md").write_text("notas\n", encoding="utf-8")
    run("initialize", {}, root=root)

    env = run(
        "record-result",
        {
            "stage": "intake",
            "content": {"conclusion": "Alcance acordado."},
            "artifact_refs": [
                {
                    "location": "mllc-artifacts/intake/brief.md",
                    "description": "Brief del proyecto",
                    "skill": "mi-encuadre",
                }
            ],
            "expected_last_seq": _last_seq(root),
        },
        root=root,
    )

    assert env["status"] == STATUS_OK, env
    (result,) = run("inspect", {}, root=root)["data"]["results_by_stage"]["intake"]
    assert result["binding"]["nuclear"] == "mi-encuadre"
    assert result["binding"]["support"] == ["apoyo"]
    assert result["artifact_refs"][1] == {
        "location": "mllc-artifacts/intake/notas.md",
        "description": None,
        "skill": "mi-encuadre",
        "auto": True,
    }


def test_record_result_rejects_a_reference_without_a_description(root: Path) -> None:
    run("initialize", {}, root=root)
    before = _journal_files(root)

    env = run(
        "record-result",
        {
            "stage": "intake",
            "content": {},
            "artifact_refs": [{"location": "mllc-artifacts/intake/brief.md", "skill": "frame-initiative"}],
            "expected_last_seq": _last_seq(root),
        },
        root=root,
    )

    assert env["status"] == STATUS_RECOVERABLE
    assert env["kind"] == "validation_error"
    assert _journal_files(root) == before


def test_the_protocol_asks_to_register_outputs_as_described_references() -> None:
    adapter_dir = Path(__file__).resolve().parents[2]
    protocol = (adapter_dir / "skills" / "mllc-operations" / "SKILL.md").read_text(encoding="utf-8")
    assert "--artifact-refs" in protocol
    for field in ('"location"', '"description"', '"skill"', '"role"'):
        assert field in protocol, field
    assert "scratch/" in protocol
    for steering in sorted((adapter_dir / "steering").glob("mllc-*.md")):
        text = steering.read_text(encoding="utf-8")
        if "record-result" in text:
            assert "--artifact-refs" in text, steering.name
