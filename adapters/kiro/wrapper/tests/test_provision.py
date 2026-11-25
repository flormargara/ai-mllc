"""Provisioning skills and the binding configuration into a project.

The framework materializes the skills into the harness's native location;
the Data Scientist never installs or authors them. The binding
configuration is project-owned, so re-provisioning never clobbers an
override.
"""

from __future__ import annotations

import json
from pathlib import Path

from mllc_kiro.provision import (
    KIRO_AGENTS_DIR,
    KIRO_BINDINGS_PATH,
    KIRO_LOCAL_CONSTITUTION_PATH,
    KIRO_SKILLS_DIR,
    KIRO_STEERING_DIR,
    LOCAL_CONSTITUTION_FILENAME,
    STEERING_SUFFIX,
    provision_agents,
    provision_binding_config,
    provision_local_constitution,
    provision_skills,
    provision_steering,
    provisioned_agents,
    provisioned_skills,
    provisioned_steering,
)

# The repo's shared nuclear-skills source. The nuclear skill each stage binds
# lives here, not under the adapter; the adapter ships only its surface skills
# (the operations protocol). Four levels up from this tests dir is the repo
# root (tests -> wrapper -> kiro -> adapters -> repo).
SHARED_SKILLS = Path(__file__).resolve().parents[4] / "skills"


def _make_skill(source: Path, name: str, body: str = "# skill\n") -> None:
    skill_dir = source / name
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(body, encoding="utf-8")


def test_skills_are_materialized_into_the_kiro_native_location(tmp_path: Path) -> None:
    source = tmp_path / "src-skills"
    _make_skill(source, "mllc-operations")
    _make_skill(source, "athena-lake-explorer")
    target = tmp_path / "project"

    provisioned = provision_skills(source, target)

    assert provisioned == ["athena-lake-explorer", "mllc-operations"]
    for name in provisioned:
        assert (target / KIRO_SKILLS_DIR / name / "SKILL.md").is_file()
    assert provisioned_skills(target) == ["athena-lake-explorer", "mllc-operations"]


def test_a_folder_without_a_manifest_is_not_a_skill(tmp_path: Path) -> None:
    source = tmp_path / "src-skills"
    _make_skill(source, "real-skill")
    (source / "not-a-skill").mkdir()  # no SKILL.md
    target = tmp_path / "project"

    assert provision_skills(source, target) == ["real-skill"]


def test_reprovisioning_refreshes_a_skill_without_duplicating(tmp_path: Path) -> None:
    source = tmp_path / "src-skills"
    _make_skill(source, "mllc-operations", body="# v1\n")
    target = tmp_path / "project"
    provision_skills(source, target)

    # The skill changes upstream; re-provisioning brings the new version.
    (source / "mllc-operations" / "SKILL.md").write_text("# v2\n", encoding="utf-8")
    provision_skills(source, target)

    materialized = target / KIRO_SKILLS_DIR / "mllc-operations" / "SKILL.md"
    assert materialized.read_text(encoding="utf-8") == "# v2\n"
    assert provisioned_skills(target) == ["mllc-operations"]


def test_binding_config_is_seeded_once_and_never_clobbered(tmp_path: Path) -> None:
    source_bindings = tmp_path / "bindings.json"
    source_bindings.write_text('{"bindings": {}}', encoding="utf-8")
    target = tmp_path / "project"

    path, written = provision_binding_config(source_bindings, target)
    assert written is True
    assert path == target / KIRO_BINDINGS_PATH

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


def test_the_adapter_ships_provisionable_skills_and_bindings() -> None:
    # The real adapter directory has a skills catalog and a binding config,
    # so a bootstrap has something to provision.
    kiro_dir = Path(__file__).resolve().parents[2]
    assert (kiro_dir / "skills" / "mllc-operations" / "SKILL.md").is_file()
    assert (kiro_dir / "bindings.json").is_file()


def test_adapted_bindings_are_provisionable_under_their_declared_name() -> None:
    # athena-lake-explorer (support, nuclear for understand/EDA) and
    # athena-feature-engineer (nuclear for features) are adapted copies of
    # skills from an external catalog. Each one's directory name must match
    # the name its own SKILL.md frontmatter declares and the name
    # bindings.json expects, so provisioning and the binding configuration
    # resolve to the same skill.
    kiro_dir = Path(__file__).resolve().parents[2]
    bindings = json.loads((kiro_dir / "bindings.json").read_text(encoding="utf-8"))

    for name in ("athena-lake-explorer", "athena-feature-engineer"):
        skill_md = SHARED_SKILLS / name / "SKILL.md"
        assert skill_md.is_file(), f"expected a provisionable skill at {skill_md}"
        assert f"name: {name}" in skill_md.read_text(encoding="utf-8")

    bound_skills = {
        skill
        for entry in bindings["bindings"].values()
        for skill in [entry["nuclear"], *entry["support"]]
    }
    assert "athena-lake-explorer" in bound_skills
    assert "athena-feature-engineer" in bound_skills


def test_intake_nuclear_skill_is_provisionable_under_its_declared_name() -> None:
    # Intake binds a framing skill that has no source in the Data Scientist's
    # catalog, so it is authored as an adopted (MLLC-owned) skill, born
    # MLLC-shaped. Its directory name must match the name its SKILL.md
    # frontmatter declares and the name the binding configuration names as
    # intake's nuclear skill, so provisioning materializes exactly the skill
    # the binding resolves to — intake runs its work through a real bound
    # skill, not framework work done by hand.
    kiro_dir = Path(__file__).resolve().parents[2]
    bindings = json.loads((kiro_dir / "bindings.json").read_text(encoding="utf-8"))

    nuclear = bindings["bindings"]["intake"]["nuclear"]
    skill_md = SHARED_SKILLS / nuclear / "SKILL.md"
    assert skill_md.is_file(), f"expected a provisionable skill at {skill_md}"
    assert f"name: {nuclear}" in skill_md.read_text(encoding="utf-8")


def test_understand_nuclear_skill_is_provisionable_under_its_declared_name() -> None:
    # Understand binds a foundational investigation skill from the Data
    # Scientist's catalog, provisioned verbatim. Its directory name must match
    # the name its SKILL.md frontmatter declares and the name the binding
    # configuration names as understand's nuclear skill, so provisioning
    # materializes exactly the skill the binding resolves to — understand runs
    # its investigation through a real bound skill, not fixture-depth work.
    kiro_dir = Path(__file__).resolve().parents[2]
    bindings = json.loads((kiro_dir / "bindings.json").read_text(encoding="utf-8"))

    nuclear = bindings["bindings"]["understand"]["nuclear"]
    skill_md = SHARED_SKILLS / nuclear / "SKILL.md"
    assert skill_md.is_file(), f"expected a provisionable skill at {skill_md}"
    assert f"name: {nuclear}" in skill_md.read_text(encoding="utf-8")


def test_observe_nuclear_skill_is_provisionable_under_its_declared_name() -> None:
    # Observe binds a universe-building skill from the Data Scientist's
    # catalog, provisioned verbatim. Its directory name must match the name
    # its SKILL.md frontmatter declares and the name the binding configuration
    # names as observe's nuclear skill, so provisioning materializes exactly
    # the skill the binding resolves to — observe runs its universe, target,
    # and validation work through a real bound skill, not fixture-depth work.
    kiro_dir = Path(__file__).resolve().parents[2]
    bindings = json.loads((kiro_dir / "bindings.json").read_text(encoding="utf-8"))

    nuclear = bindings["bindings"]["observe"]["nuclear"]
    skill_md = SHARED_SKILLS / nuclear / "SKILL.md"
    assert skill_md.is_file(), f"expected a provisionable skill at {skill_md}"
    assert f"name: {nuclear}" in skill_md.read_text(encoding="utf-8")


def test_features_nuclear_skill_is_provisionable_under_its_declared_name() -> None:
    # Features binds a feature-engineering skill from the Data Scientist's
    # catalog, provisioned as a synced copy (staleness fixes plus minimal
    # additive input notes, no MLLC-specific reshaping). Its directory name
    # must match the name its SKILL.md frontmatter declares and the name the
    # binding configuration names as features's nuclear skill, so provisioning
    # materializes exactly the skill the binding resolves to — features runs
    # its harvesting and reuse work through a real bound skill, not
    # fixture-depth work.
    kiro_dir = Path(__file__).resolve().parents[2]
    bindings = json.loads((kiro_dir / "bindings.json").read_text(encoding="utf-8"))

    nuclear = bindings["bindings"]["features"]["nuclear"]
    skill_md = SHARED_SKILLS / nuclear / "SKILL.md"
    assert skill_md.is_file(), f"expected a provisionable skill at {skill_md}"
    assert f"name: {nuclear}" in skill_md.read_text(encoding="utf-8")


def test_dataset_nuclear_skill_is_provisionable_under_its_declared_name() -> None:
    # Dataset binds a dataset-building skill from the Data Scientist's catalog,
    # provisioned as a synced copy (staleness fixes plus minimal additive input
    # and output-location notes, no MLLC-specific reshaping). Its directory name
    # must match the name its SKILL.md frontmatter declares and the name the
    # binding configuration names as dataset's nuclear skill, so provisioning
    # materializes exactly the skill the binding resolves to — dataset runs its
    # assembly and integrity-gate work through a real bound skill, not
    # fixture-depth work.
    kiro_dir = Path(__file__).resolve().parents[2]
    bindings = json.loads((kiro_dir / "bindings.json").read_text(encoding="utf-8"))

    nuclear = bindings["bindings"]["dataset"]["nuclear"]
    skill_md = SHARED_SKILLS / nuclear / "SKILL.md"
    assert skill_md.is_file(), f"expected a provisionable skill at {skill_md}"
    assert f"name: {nuclear}" in skill_md.read_text(encoding="utf-8")


def test_model_nuclear_skill_is_provisionable_under_its_declared_name() -> None:
    # Model binds a modeling-copilot skill from the Data Scientist's catalog,
    # provisioned as a synced copy (minimal additive prefer-supplied-else-default
    # notes for the dataset inputs and the artifact location, no MLLC-specific
    # reshaping). Its directory name must match the name its SKILL.md frontmatter
    # declares and the name the binding configuration names as model's nuclear
    # skill, so provisioning materializes exactly the skill the binding resolves
    # to — model runs its experiment and evaluation work through a real bound
    # skill, not fixture-depth work.
    kiro_dir = Path(__file__).resolve().parents[2]
    bindings = json.loads((kiro_dir / "bindings.json").read_text(encoding="utf-8"))

    nuclear = bindings["bindings"]["model"]["nuclear"]
    skill_md = SHARED_SKILLS / nuclear / "SKILL.md"
    assert skill_md.is_file(), f"expected a provisionable skill at {skill_md}"
    assert f"name: {nuclear}" in skill_md.read_text(encoding="utf-8")


def test_deploy_nuclear_skill_is_provisionable_under_its_declared_name() -> None:
    # The optional deployment stage binds the MLOps productionization skill
    # from the Data Scientist's catalog, provisioned as a synced copy (minimal
    # additive prefer-supplied-else-default notes for the model inputs and the
    # artifact location, no MLLC-specific reshaping). Its directory name must
    # match the name its SKILL.md frontmatter declares and the name the binding
    # configuration names as deploy's nuclear skill, so provisioning materializes
    # exactly the skill the binding resolves to — deployment authors its
    # artifacts through a real bound skill, not fixture-depth work.
    kiro_dir = Path(__file__).resolve().parents[2]
    bindings = json.loads((kiro_dir / "bindings.json").read_text(encoding="utf-8"))

    nuclear = bindings["bindings"]["deploy"]["nuclear"]
    skill_md = SHARED_SKILLS / nuclear / "SKILL.md"
    assert skill_md.is_file(), f"expected a provisionable skill at {skill_md}"
    assert f"name: {nuclear}" in skill_md.read_text(encoding="utf-8")



def _write(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def test_steering_is_rendered_into_the_kiro_native_location(tmp_path: Path) -> None:
    source = tmp_path / "steering"
    _write(source / "mllc.md", "---\ninclusion: manual\n---\n# /mllc\n")
    _write(source / "mllc-constitution.md", "# base\n")
    # A non-steering file is ignored.
    _write(source / "README.txt", "ignore me\n")
    target = tmp_path / "project"

    rendered = provision_steering(source, target)

    assert rendered == ["mllc", "mllc-constitution"]
    for name in rendered:
        assert (target / KIRO_STEERING_DIR / f"{name}.md").is_file()
    assert provisioned_steering(target) == ["mllc", "mllc-constitution"]


def test_agents_are_rendered_into_the_kiro_native_location(tmp_path: Path) -> None:
    source = tmp_path / "agents"
    _write(source / "mllc.json", '{"name": "mllc"}\n')
    # A non-agent file is ignored.
    _write(source / "notes.md", "not an agent\n")
    target = tmp_path / "project"

    rendered = provision_agents(source, target)

    assert rendered == ["mllc"]
    assert (target / KIRO_AGENTS_DIR / "mllc.json").is_file()
    assert provisioned_agents(target) == ["mllc"]


def test_reprovisioning_refreshes_steering_without_duplicating(tmp_path: Path) -> None:
    source = tmp_path / "steering"
    _write(source / "mllc-intake.md", "---\ninclusion: manual\n---\n# /mllc-intake v1\n")
    target = tmp_path / "project"
    provision_steering(source, target)

    _write(source / "mllc-intake.md", "---\ninclusion: manual\n---\n# /mllc-intake v2\n")
    provision_steering(source, target)

    rendered = target / KIRO_STEERING_DIR / "mllc-intake.md"
    assert "# /mllc-intake v2" in rendered.read_text(encoding="utf-8")
    assert provisioned_steering(target) == ["mllc-intake"]


def test_local_constitution_is_seeded_once_and_never_clobbered(tmp_path: Path) -> None:
    template = tmp_path / "local-constitution-template.md"
    template.write_text("# local stub\n", encoding="utf-8")
    target = tmp_path / "project"

    path, written = provision_local_constitution(template, target)
    assert written is True
    assert path == target / KIRO_LOCAL_CONSTITUTION_PATH

    # The Data Scientist fills it in for the project.
    path.write_text("# our project's local charter\n", encoding="utf-8")

    path2, written2 = provision_local_constitution(template, target)
    assert written2 is False
    assert "our project's local charter" in path2.read_text(encoding="utf-8")


def test_local_constitution_can_be_force_overwritten(tmp_path: Path) -> None:
    template = tmp_path / "local-constitution-template.md"
    template.write_text("# v1\n", encoding="utf-8")
    target = tmp_path / "project"
    provision_local_constitution(template, target)

    template.write_text("# v2\n", encoding="utf-8")
    path, written = provision_local_constitution(template, target, overwrite=True)
    assert written is True
    assert "# v2" in path.read_text(encoding="utf-8")


def test_shipped_steering_never_includes_the_local_constitution() -> None:
    # The local constitution is project-owned and seeded separately with the
    # seed-once-never-clobber rule. If it ever shipped inside steering/, a
    # re-provision would clobber a project's edits, because provision_steering
    # refreshes every framework-owned steering file it finds. Guard that the
    # shipped steering surface never carries it.
    kiro_dir = Path(__file__).resolve().parents[2]
    shipped = {p.name for p in (kiro_dir / "steering").glob(f"*{STEERING_SUFFIX}")}
    assert shipped, "expected the adapter to ship a steering surface"
    assert LOCAL_CONSTITUTION_FILENAME not in shipped


def test_the_adapter_ships_a_renderable_steering_surface_and_agent() -> None:
    # The real adapter directory ships the steering surface (router, base
    # constitution, metacontract, stage tokens), the agent, and the local
    # constitution template, so a bootstrap has the full surface to render.
    kiro_dir = Path(__file__).resolve().parents[2]
    assert (kiro_dir / "steering" / "mllc.md").is_file()
    assert (kiro_dir / "steering" / "mllc-constitution.md").is_file()
    assert (kiro_dir / "steering" / "mllc-metacontract.md").is_file()
    assert (kiro_dir / "agents" / "mllc.json").is_file()
    assert (kiro_dir / "local-constitution-template.md").is_file()


def test_the_notebook_report_skill_is_provisioned_with_its_template(tmp_path: Path) -> None:
    target = tmp_path / "project"
    provision_skills(SHARED_SKILLS, target)

    skill = target / KIRO_SKILLS_DIR / "notebook-report"
    assert (skill / "SKILL.md").is_file()
    assert (skill / "assets" / "report-template.md").is_file()
    assert (skill / "assets" / "reporte_figuras" / "figura-1.png").is_file()


def test_the_feature_selection_skill_is_provisioned(tmp_path: Path) -> None:
    target = tmp_path / "project"
    provision_skills(SHARED_SKILLS, target)

    skill = target / KIRO_SKILLS_DIR / "feature-selection"
    assert (skill / "SKILL.md").is_file()
    assert "name: feature-selection" in (skill / "SKILL.md").read_text(encoding="utf-8")
