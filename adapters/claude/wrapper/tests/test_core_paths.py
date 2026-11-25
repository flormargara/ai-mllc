"""The Claude Code surface hands the core its paths; the core resolves the rest.

The binding and the artifact location are resolved by the core from the
paths this surface passes. The provisioned protocol and stage skills pass
those paths on every ``compose-context`` call and leave reading the binding
configuration or choosing an artifact path to the core.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from mllc_core.cli import main as core_main
from mllc_claude.provision import (
    CLAUDE_SKILLS_DIR,
    provision_binding_config,
    provision_skills,
)

ADAPTER_DIR = Path(__file__).resolve().parents[2]
CORE_PATH_FLAGS = "--config-dir .claude --artifact-root mllc-artifacts"
_COMPOSE = re.compile(r"mllc-core compose-context --stage \S+(?P<rest>[^\n`]*)")
_RECORD = re.compile(r"mllc-core record-result --stage \S+(?P<rest>[^\n`]*)")


def _provisioned_surface(project: Path) -> dict[str, str]:
    provision_skills(ADAPTER_DIR / "skills", project)
    skills_dir = project / CLAUDE_SKILLS_DIR
    return {
        p.parent.name: p.read_text(encoding="utf-8")
        for p in skills_dir.glob("mllc*/SKILL.md")
    }


def test_every_compose_context_call_passes_the_claude_paths(tmp_path: Path) -> None:
    surface = _provisioned_surface(tmp_path / "project")
    calls = [
        (name, m.group("rest"))
        for name, text in surface.items()
        for m in _COMPOSE.finditer(text)
    ]
    assert any(name == "mllc-operations" for name, _ in calls)
    for name, rest in calls:
        assert CORE_PATH_FLAGS in rest, f"{name}: compose-context without the Claude Code paths"


def test_every_record_result_call_passes_the_claude_paths(tmp_path: Path) -> None:
    # The core registers the stage's unreferenced outputs and stamps the
    # effective binding from these paths when it records a result.
    surface = _provisioned_surface(tmp_path / "project")
    calls = [
        (name, m.group("rest"))
        for name, text in surface.items()
        for m in _RECORD.finditer(text)
    ]
    assert any(name == "mllc-operations" for name, _ in calls)
    for name, rest in calls:
        assert CORE_PATH_FLAGS in rest, f"{name}: record-result without the Claude Code paths"


def test_the_protocol_asks_to_register_outputs_as_described_references(tmp_path: Path) -> None:
    protocol = _provisioned_surface(tmp_path / "project")["mllc-operations"]
    assert "--artifact-refs" in protocol
    for field in ('"location"', '"description"', '"skill"', '"role"'):
        assert field in protocol, field
    assert "scratch/" in protocol


def test_the_surface_leaves_binding_and_artifact_resolution_to_the_core(
    tmp_path: Path,
) -> None:
    surface = _provisioned_surface(tmp_path / "project")
    assert "mllc-operations" in surface
    for name, text in surface.items():
        if name == "mllc-metacontract":
            continue  # names where the Data Scientist overrides a binding
        assert "mllc-bindings.json" not in text, name
        assert "mllc-artifacts/" not in text, name


def test_the_protocol_paths_resolve_the_seeded_binding(tmp_path: Path, capsys) -> None:
    # Run the core exactly as the protocol says, from the project root of a
    # provisioned project whose Data Scientist overrode a binding.
    project = tmp_path / "project"
    path, _ = provision_binding_config(ADAPTER_DIR / "bindings.json", project)
    config = json.loads(path.read_text(encoding="utf-8"))
    config["bindings"]["intake"]["nuclear"] = "my-framing-skill"
    path.write_text(json.dumps(config), encoding="utf-8")

    cwd = os.getcwd()
    os.chdir(project)
    try:
        assert core_main(["initialize"]) == 0
        capsys.readouterr()
        argv = ["compose-context", "--stage", "intake", *CORE_PATH_FLAGS.split()]
        assert core_main(argv) == 0
    finally:
        os.chdir(cwd)
    context = json.loads(capsys.readouterr().out)
    assert context["binding"]["nuclear"] == "my-framing-skill"
    assert context["artifact_location"]["stage_dir"] == "mllc-artifacts/intake"


def test_the_protocol_explains_asking_for_more_context_with_inspect(
    tmp_path: Path, capsys
) -> None:
    protocol = _provisioned_surface(tmp_path / "project")["mllc-operations"]
    assert "mllc-core inspect --stage <stage>" in protocol
    assert "mllc-core inspect --result-id <id>" in protocol

    # The requests the protocol names are real core flags.
    root = str(tmp_path / ".mllc")
    assert core_main(["--root", root, "initialize"]) == 0
    capsys.readouterr()
    assert core_main(["--root", root, "inspect", "--stage", "intake"]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "not_found"
