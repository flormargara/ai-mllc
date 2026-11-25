"""Rendering the delivery surface into a project's Cursor-native layout.

The adapter renders the surface's skills and rules into Cursor's native
locations, and provisions the nuclear skills the bindings resolve; the Data
Scientist never installs or authors them. The binding configuration and the
local constitution are project-owned, so re-provisioning refreshes the
framework-owned surface without clobbering a project's edits.
"""

from __future__ import annotations

import json
from pathlib import Path

from mllc_cursor.provision import (
    CURSOR_BINDINGS_PATH,
    CURSOR_LOCAL_CONSTITUTION_PATH,
    CURSOR_RULES_DIR,
    CURSOR_SKILLS_DIR,
    LOCAL_CONSTITUTION_FILENAME,
    RULE_SUFFIX,
    provision_binding_config,
    provision_local_constitution,
    provision_rules,
    provision_skills,
    provisioned_rules,
    provisioned_skills,
)

# The adapter's Cursor directory and the repo's shared nuclear-skills source.
# The nuclear skill each stage binds lives in the shared source, not under the
# adapter; the adapter ships only its surface skills and rules.
ADAPTER_DIR = Path(__file__).resolve().parents[2]
SHARED_SKILLS = Path(__file__).resolve().parents[4] / "skills"


def _write(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def _make_skill(source: Path, name: str, body: str = "# skill\n") -> None:
    skill_dir = source / name
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(body, encoding="utf-8")


def test_skills_are_materialized_into_the_cursor_native_location(tmp_path: Path) -> None:
    source = tmp_path / "skills"
    _make_skill(source, "mllc")
    _make_skill(source, "mllc-intake")
    target = tmp_path / "project"

    provisioned = provision_skills(source, target)

    assert provisioned == ["mllc", "mllc-intake"]
    for name in provisioned:
        assert (target / CURSOR_SKILLS_DIR / name / "SKILL.md").is_file()
    assert provisioned_skills(target) == ["mllc", "mllc-intake"]


def test_a_folder_without_a_manifest_is_not_a_skill(tmp_path: Path) -> None:
    source = tmp_path / "skills"
    _make_skill(source, "real-skill")
    (source / "not-a-skill").mkdir()  # no SKILL.md
    target = tmp_path / "project"

    assert provision_skills(source, target) == ["real-skill"]


def test_reprovisioning_refreshes_a_skill_without_duplicating(tmp_path: Path) -> None:
    source = tmp_path / "skills"
    _make_skill(source, "mllc-intake", body="# v1\n")
    target = tmp_path / "project"
    provision_skills(source, target)

    (source / "mllc-intake" / "SKILL.md").write_text("# v2\n", encoding="utf-8")
    provision_skills(source, target)

    materialized = target / CURSOR_SKILLS_DIR / "mllc-intake" / "SKILL.md"
    assert materialized.read_text(encoding="utf-8") == "# v2\n"
    assert provisioned_skills(target) == ["mllc-intake"]


def test_rules_are_rendered_into_the_cursor_native_location(tmp_path: Path) -> None:
    source = tmp_path / "rules"
    _write(source / "mllc-constitution.mdc", "---\nalwaysApply: true\n---\n# base\n")
    _write(source / "mllc-agent.mdc", "---\nalwaysApply: true\n---\n# agent\n")
    # A plain .md dropped in a rules dir is not a Cursor rule and is ignored.
    _write(source / "notes.md", "not a rule\n")
    target = tmp_path / "project"

    rendered = provision_rules(source, target)

    assert rendered == ["mllc-agent", "mllc-constitution"]
    for name in rendered:
        assert (target / CURSOR_RULES_DIR / f"{name}.mdc").is_file()
    assert provisioned_rules(target) == ["mllc-agent", "mllc-constitution"]


def test_reprovisioning_refreshes_a_rule_without_duplicating(tmp_path: Path) -> None:
    source = tmp_path / "rules"
    _write(source / "mllc-agent.mdc", "---\nalwaysApply: true\n---\n# v1\n")
    target = tmp_path / "project"
    provision_rules(source, target)

    _write(source / "mllc-agent.mdc", "---\nalwaysApply: true\n---\n# v2\n")
    provision_rules(source, target)

    rendered = target / CURSOR_RULES_DIR / "mllc-agent.mdc"
    assert "# v2" in rendered.read_text(encoding="utf-8")
    assert provisioned_rules(target) == ["mllc-agent"]


def test_binding_config_is_seeded_once_and_never_clobbered(tmp_path: Path) -> None:
    source_bindings = tmp_path / "bindings.json"
    source_bindings.write_text('{"bindings": {}}', encoding="utf-8")
    target = tmp_path / "project"

    path, written = provision_binding_config(source_bindings, target)
    assert written is True
    assert path == target / CURSOR_BINDINGS_PATH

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
    template = tmp_path / "local-constitution-template.mdc"
    template.write_text("---\nalwaysApply: true\n---\n# local stub\n", encoding="utf-8")
    target = tmp_path / "project"

    path, written = provision_local_constitution(template, target)
    assert written is True
    assert path == target / CURSOR_LOCAL_CONSTITUTION_PATH

    # The Data Scientist fills it in for the project.
    path.write_text("# our project's local charter\n", encoding="utf-8")

    path2, written2 = provision_local_constitution(template, target)
    assert written2 is False
    assert "our project's local charter" in path2.read_text(encoding="utf-8")


def test_the_adapter_ships_a_renderable_surface_and_bindings() -> None:
    # The real adapter directory ships the surface skills, the rules, a
    # binding config, and a local constitution template, so a bootstrap has
    # something to render.
    assert (ADAPTER_DIR / "skills" / "mllc" / "SKILL.md").is_file()
    assert (ADAPTER_DIR / "skills" / "mllc-operations" / "SKILL.md").is_file()
    assert (ADAPTER_DIR / "rules" / "mllc-constitution.mdc").is_file()
    assert (ADAPTER_DIR / "rules" / "mllc-agent.mdc").is_file()
    assert (ADAPTER_DIR / "bindings.json").is_file()
    assert (ADAPTER_DIR / "local-constitution-template.mdc").is_file()


def test_shipped_binding_config_is_valid_and_covers_every_stage() -> None:
    # The shipped bindings.json is what bootstrap seeds; it must parse and
    # bind a nuclear skill for each of the seven stages the surface exposes
    # (the six obligatory stages plus the optional deploy).
    raw = json.loads((ADAPTER_DIR / "bindings.json").read_text(encoding="utf-8"))
    bindings = raw["bindings"]
    assert set(bindings) == {
        "intake",
        "understand",
        "observe",
        "features",
        "dataset",
        "model",
        "deploy",
    }
    for stage, entry in bindings.items():
        assert entry["nuclear"], f"stage {stage} must bind a nuclear skill"


def test_every_bound_nuclear_skill_is_provisionable_from_the_shared_source() -> None:
    # Each stage's nuclear skill is read from the repo's shared skills source,
    # the same set Kiro provisions. Its directory name must match the name its
    # SKILL.md frontmatter declares and the name the binding configuration
    # names, so provisioning materializes exactly the skill the binding
    # resolves to — including the optional deploy stage's sagemaker-mlops-pipeline.
    bindings = json.loads((ADAPTER_DIR / "bindings.json").read_text(encoding="utf-8"))
    for stage, entry in bindings["bindings"].items():
        nuclear = entry["nuclear"]
        skill_md = SHARED_SKILLS / nuclear / "SKILL.md"
        assert skill_md.is_file(), (
            f"stage {stage} binds {nuclear}, missing from the shared source"
        )
        assert f"name: {nuclear}" in skill_md.read_text(encoding="utf-8")


def test_shipped_rules_never_include_the_local_constitution() -> None:
    # The local constitution is project-owned and seeded separately with the
    # seed-once-never-clobber rule. If it ever shipped inside rules/, a
    # re-provision would clobber a project's edits, because provision_rules
    # refreshes every framework-owned rule it finds. Guard that the shipped
    # rules surface never carries it.
    shipped = {p.name for p in (ADAPTER_DIR / "rules").glob(f"*{RULE_SUFFIX}")}
    assert shipped, "expected the adapter to ship a rules surface"
    assert LOCAL_CONSTITUTION_FILENAME not in shipped


def test_the_notebook_report_skill_is_provisioned_with_its_template(tmp_path: Path) -> None:
    target = tmp_path / "project"
    provision_skills(SHARED_SKILLS, target)

    skill = target / CURSOR_SKILLS_DIR / "notebook-report"
    assert (skill / "SKILL.md").is_file()
    assert (skill / "assets" / "report-template.md").is_file()
    assert (skill / "assets" / "reporte_figuras" / "figura-1.png").is_file()


def test_the_feature_selection_skill_is_provisioned(tmp_path: Path) -> None:
    target = tmp_path / "project"
    provision_skills(SHARED_SKILLS, target)

    skill = target / CURSOR_SKILLS_DIR / "feature-selection"
    assert (skill / "SKILL.md").is_file()
    assert "name: feature-selection" in (skill / "SKILL.md").read_text(encoding="utf-8")
