"""Rendering the delivery surface into a project's Copilot-native layout.

The adapter renders the surface's skills and instructions into Copilot's
native locations; the Data Scientist never installs or authors them. The
binding configuration and the local constitution are project-owned, so
re-provisioning refreshes the framework-owned surface without clobbering a
project's edits.
"""

from __future__ import annotations

import json
from pathlib import Path

from mllc_copilot.provision import (
    COPILOT_BINDINGS_PATH,
    COPILOT_INSTRUCTIONS_DIR,
    COPILOT_LOCAL_CONSTITUTION_PATH,
    COPILOT_SKILLS_DIR,
    SKILL_MANIFEST,
    bound_skill_names,
    provision_binding_config,
    provision_instructions,
    provision_local_constitution,
    provision_skills,
    provisioned_instructions,
    provisioned_skills,
)

# The repo's shared skills source (tests -> wrapper -> copilot -> adapters -> repo).
SHARED_SKILLS = Path(__file__).resolve().parents[4] / "skills"


def _write(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def _write_skill(skills_dir: Path, name: str, body: str) -> None:
    _write(skills_dir / name / SKILL_MANIFEST, body)


def test_skills_are_rendered_into_the_copilot_native_location(tmp_path: Path) -> None:
    source = tmp_path / "skills"
    _write_skill(source, "mllc", "---\nname: mllc\n---\n# router\n")
    _write_skill(source, "mllc-intake", "---\nname: mllc-intake\n---\n# intake\n")
    # A folder without a SKILL.md is not a skill and is ignored.
    (source / "not-a-skill").mkdir(parents=True)
    target = tmp_path / "project"

    rendered = provision_skills(source, target)

    assert rendered == ["mllc", "mllc-intake"]
    for name in rendered:
        assert (target / COPILOT_SKILLS_DIR / name / SKILL_MANIFEST).is_file()
    assert provisioned_skills(target) == ["mllc", "mllc-intake"]


def test_instructions_are_rendered_into_the_copilot_native_location(
    tmp_path: Path,
) -> None:
    source = tmp_path / "instructions"
    _write(source / "mllc-constitution.instructions.md", "---\napplyTo: '**'\n---\n# base\n")
    _write(source / "mllc-agent.instructions.md", "---\napplyTo: '**'\n---\n# agent\n")
    # A plain .md that is not an *.instructions.md is ignored.
    _write(source / "notes.md", "not an instruction\n")
    target = tmp_path / "project"

    rendered = provision_instructions(source, target)

    assert rendered == ["mllc-agent", "mllc-constitution"]
    for name in rendered:
        assert (
            target / COPILOT_INSTRUCTIONS_DIR / f"{name}.instructions.md"
        ).is_file()
    assert provisioned_instructions(target) == ["mllc-agent", "mllc-constitution"]


def test_reprovisioning_refreshes_a_skill_without_duplicating(tmp_path: Path) -> None:
    source = tmp_path / "skills"
    _write_skill(source, "mllc-intake", "---\nname: mllc-intake\n---\n# v1\n")
    target = tmp_path / "project"
    provision_skills(source, target)

    _write_skill(source, "mllc-intake", "---\nname: mllc-intake\n---\n# v2\n")
    provision_skills(source, target)

    rendered = target / COPILOT_SKILLS_DIR / "mllc-intake" / SKILL_MANIFEST
    assert "# v2" in rendered.read_text(encoding="utf-8")
    assert provisioned_skills(target) == ["mllc-intake"]


def test_reprovisioning_prunes_stale_files_inside_a_skill(tmp_path: Path) -> None:
    # A skill is replaced wholesale on re-provision, so a resource dropped
    # from the source disappears from the project rather than lingering.
    source = tmp_path / "skills"
    _write_skill(source, "mllc-intake", "---\nname: mllc-intake\n---\n# intake\n")
    _write(source / "mllc-intake" / "references" / "old.md", "stale\n")
    target = tmp_path / "project"
    provision_skills(source, target)

    (source / "mllc-intake" / "references" / "old.md").unlink()
    provision_skills(source, target)

    assert not (
        target / COPILOT_SKILLS_DIR / "mllc-intake" / "references" / "old.md"
    ).exists()


def test_only_the_named_skills_are_rendered(tmp_path: Path) -> None:
    source = tmp_path / "skills"
    _write_skill(source, "kept", "---\nname: kept\n---\n# kept\n")
    _write_skill(source, "left-out", "---\nname: left-out\n---\n# left out\n")
    target = tmp_path / "project"

    assert provision_skills(source, target, only={"kept"}) == ["kept"]
    assert provisioned_skills(target) == ["kept"]


def test_bound_skill_names_lists_nuclear_and_support_skills(tmp_path: Path) -> None:
    bindings = tmp_path / "bindings.json"
    bindings.write_text(
        json.dumps(
            {
                "bindings": {
                    "a": {"nuclear": "n1", "support": ["s1", "s2"]},
                    "b": {"nuclear": "n2", "support": ["s1"]},
                }
            }
        ),
        encoding="utf-8",
    )
    assert bound_skill_names(bindings) == ["n1", "n2", "s1", "s2"]


def test_binding_config_is_seeded_once_and_never_clobbered(tmp_path: Path) -> None:
    source_bindings = tmp_path / "bindings.json"
    source_bindings.write_text('{"bindings": {}}', encoding="utf-8")
    target = tmp_path / "project"

    path, written = provision_binding_config(source_bindings, target)
    assert written is True
    assert path == target / COPILOT_BINDINGS_PATH

    # A Data Scientist edits the project's binding config.
    path.write_text('{"bindings": {"model": {"nuclear": "custom"}}}', encoding="utf-8")

    # Re-provisioning keeps the edit; it does not overwrite it.
    path2, written2 = provision_binding_config(source_bindings, target)
    assert written2 is False
    assert "custom" in path2.read_text(encoding="utf-8")


def test_binding_config_can_be_force_overwritten(tmp_path: Path) -> None:
    source_bindings = tmp_path / "bindings.json"
    source_bindings.write_text('{"bindings": {"a": 1}}', encoding="utf-8")
    target = tmp_path / "project"
    provision_binding_config(source_bindings, target)

    source_bindings.write_text('{"bindings": {"a": 2}}', encoding="utf-8")
    path, written = provision_binding_config(source_bindings, target, overwrite=True)
    assert written is True
    assert '"a": 2' in path.read_text(encoding="utf-8")


def test_local_constitution_is_seeded_once_and_never_clobbered(tmp_path: Path) -> None:
    template = tmp_path / "local-constitution-template.instructions.md"
    template.write_text("---\napplyTo: '**'\n---\n# local stub\n", encoding="utf-8")
    target = tmp_path / "project"

    path, written = provision_local_constitution(template, target)
    assert written is True
    assert path == target / COPILOT_LOCAL_CONSTITUTION_PATH

    # The Data Scientist fills it in for the project.
    path.write_text("# our project's local charter\n", encoding="utf-8")

    path2, written2 = provision_local_constitution(template, target)
    assert written2 is False
    assert "our project's local charter" in path2.read_text(encoding="utf-8")


def test_the_adapter_ships_a_renderable_surface_and_bindings(adapter_dir: Path) -> None:
    # The real adapter directory ships skills, instructions, a binding
    # config, and a local constitution template, so a bootstrap has
    # something to render.
    assert (adapter_dir / "skills" / "mllc" / SKILL_MANIFEST).is_file()
    assert (
        adapter_dir / "instructions" / "mllc-constitution.instructions.md"
    ).is_file()
    assert (adapter_dir / "bindings.json").is_file()
    assert (adapter_dir / "local-constitution-template.instructions.md").is_file()


def test_shipped_binding_config_is_valid_and_covers_every_stage(
    adapter_dir: Path,
) -> None:
    # The shipped bindings.json is what bootstrap seeds; it must parse and
    # bind a nuclear skill for each of the six stages the surface exposes.
    raw = json.loads((adapter_dir / "bindings.json").read_text(encoding="utf-8"))
    bindings = raw["bindings"]
    assert set(bindings) == {
        "intake",
        "understand",
        "observe",
        "features",
        "dataset",
        "model",
    }
    for stage, entry in bindings.items():
        assert entry["nuclear"], f"stage {stage} must bind a nuclear skill"


def test_the_notebook_report_skill_is_provisioned_with_its_template(tmp_path: Path) -> None:
    target = tmp_path / "project"
    provision_skills(SHARED_SKILLS, target)

    skill = target / COPILOT_SKILLS_DIR / "notebook-report"
    assert (skill / SKILL_MANIFEST).is_file()
    assert (skill / "assets" / "report-template.md").is_file()
    assert (skill / "assets" / "reporte_figuras" / "figura-1.png").is_file()


def test_the_feature_selection_skill_is_provisioned(tmp_path: Path) -> None:
    target = tmp_path / "project"
    provision_skills(SHARED_SKILLS, target)

    skill = target / COPILOT_SKILLS_DIR / "feature-selection"
    assert (skill / SKILL_MANIFEST).is_file()
    assert "name: feature-selection" in (skill / SKILL_MANIFEST).read_text(encoding="utf-8")
