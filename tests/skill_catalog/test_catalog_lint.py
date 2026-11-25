"""Lint of the shared skill catalog (`skills/`).

Behaviour is checked through `lint_catalog`, the lint's public entry point:
synthetic catalogs prove each rule, and the real catalog proves the repo state.
"""

from pathlib import Path

import pytest

from catalog_lint import (
    ABSOLUTE_PATH,
    BROKEN_LINK,
    FORBIDDEN_MENTION,
    MISSING_BOUND_SKILL,
    VERBATIM_SKILLS,
    lint_bindings,
    load_binding_sources,
    lint_catalog,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_CATALOG = REPO_ROOT / "skills"


def make_catalog(tmp_path: Path, files: dict[str, str]) -> Path:
    root = tmp_path / "skills"
    for rel, text in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return root


def rules_by_file(violations):
    return {(v.file, v.rule) for v in violations}


# --- synthetic catalogs: each rule ---------------------------------------


def test_clean_catalog_has_no_violations(tmp_path):
    root = make_catalog(
        tmp_path,
        {
            "alpha/SKILL.md": "# Alpha\n\nSee [ref](reference/a.md).\n",
            "alpha/reference/a.md": "Back to [skill](../SKILL.md#alpha).\n",
        },
    )
    assert lint_catalog(root) == []


@pytest.mark.parametrize(
    "text",
    [
        "Run `/home/someone/.agents/skills/alpha/run.sh`.\n",
        "Open /Users/someone/project/notes.md\n",
        "Use C:\\Users\\someone\\project\\x.csv\n",
    ],
)
def test_absolute_machine_paths_are_reported(tmp_path, text):
    root = make_catalog(tmp_path, {"alpha/SKILL.md": text})
    violations = lint_catalog(root)
    assert rules_by_file(violations) == {("skills/alpha/SKILL.md", ABSOLUTE_PATH)}


def test_container_and_home_relative_paths_are_not_absolute_machine_paths(tmp_path):
    root = make_catalog(
        tmp_path,
        {
            "alpha/SKILL.md": (
                "Mounted at /opt/ml/processing/input/ and s3://bucket/home/x.\n"
                "Installed under ~/.agents/skills/alpha.\n"
            )
        },
    )
    assert lint_catalog(root) == []


def test_broken_relative_link_is_reported_with_file_and_line(tmp_path):
    root = make_catalog(
        tmp_path, {"alpha/SKILL.md": "# Alpha\n\nSee [gone](reference/gone.md).\n"}
    )
    (violation,) = lint_catalog(root)
    assert violation.file == "skills/alpha/SKILL.md"
    assert violation.rule == BROKEN_LINK
    assert violation.line == 3
    assert "reference/gone.md" in violation.detail
    rendered = str(violation)
    assert "skills/alpha/SKILL.md" in rendered and BROKEN_LINK in rendered


def test_links_that_are_not_relative_file_links_are_ignored(tmp_path):
    root = make_catalog(
        tmp_path,
        {
            "alpha/SKILL.md": (
                "[web](https://example.com/x) [mail](mailto:a@b.c) [here](#section)\n"
                "[template](query_01_<purpose>.sql)\n"
                "```\n[example](does/not/exist.md)\n```\n"
            )
        },
    )
    assert lint_catalog(root) == []


def test_cross_skill_link_resolves_against_the_shared_source(tmp_path):
    root = make_catalog(
        tmp_path,
        {
            "alpha/SKILL.md": "[infra](../beta/reference/infra.md)\n",
            "beta/SKILL.md": "# Beta\n",
        },
    )
    violations = lint_catalog(root)
    assert rules_by_file(violations) == {("skills/alpha/SKILL.md", BROKEN_LINK)}


@pytest.mark.parametrize(
    "text",
    [
        "Ciclo model_dev: eda -> universo\n",
        "Layout: model-dev-scaffold\n",
        "Look under <project>/attachments/ for it\n",
        "El próximo skill es modeling-dataset-builder.\n",
        "The next skill is ml-modeling-lab.\n",
    ],
)
def test_cycle_mentions_are_reported(tmp_path, text):
    root = make_catalog(tmp_path, {"alpha/SKILL.md": text})
    violations = lint_catalog(root)
    assert rules_by_file(violations) == {("skills/alpha/SKILL.md", FORBIDDEN_MENTION)}


def test_verbatim_skills_are_exempt_from_mentions_but_not_from_links(tmp_path):
    verbatim = sorted(VERBATIM_SKILLS)[0]
    root = make_catalog(
        tmp_path,
        {f"{verbatim}/SKILL.md": "Mentions model_dev. See [gone](gone.md).\n"},
    )
    violations = lint_catalog(root)
    assert rules_by_file(violations) == {(f"skills/{verbatim}/SKILL.md", BROKEN_LINK)}


# --- bindings name provisioned skills --------------------------------------


def binding_source(**stages):
    """A reference binding configuration: stage -> (nuclear, support skills)."""
    return {
        stage: {"capabilities": ["x"], "nuclear": nuclear, "support": list(support)}
        for stage, (nuclear, support) in stages.items()
    }


def test_bindings_naming_catalog_skills_are_clean(tmp_path):
    root = make_catalog(tmp_path, {"alpha/SKILL.md": "# A\n", "beta/SKILL.md": "# B\n"})
    sources = {"adapters/kiro/bindings.json": binding_source(observe=("alpha", ["beta"]))}
    assert lint_bindings(root, sources) == []


def test_binding_naming_a_missing_nuclear_skill_names_file_stage_and_skill(tmp_path):
    root = make_catalog(tmp_path, {"alpha/SKILL.md": "# A\n"})
    sources = {"adapters/kiro/bindings.json": binding_source(observe=("ghost", ["alpha"]))}
    (violation,) = lint_bindings(root, sources)
    assert violation.rule == MISSING_BOUND_SKILL
    assert violation.file == "adapters/kiro/bindings.json"
    for part in ("observe", "ghost", "nuclear"):
        assert part in violation.detail
    rendered = str(violation)
    assert "adapters/kiro/bindings.json" in rendered and "observe" in rendered and "ghost" in rendered


def test_binding_naming_a_missing_support_skill_is_reported(tmp_path):
    root = make_catalog(tmp_path, {"alpha/SKILL.md": "# A\n"})
    sources = {"adapters/cursor/bindings.json": binding_source(model=("alpha", ["alpha", "ghost"]))}
    (violation,) = lint_bindings(root, sources)
    assert (violation.file, violation.rule) == ("adapters/cursor/bindings.json", MISSING_BOUND_SKILL)
    assert "model" in violation.detail and "ghost" in violation.detail and "support" in violation.detail


def test_every_binding_source_is_checked_independently(tmp_path):
    root = make_catalog(tmp_path, {"alpha/SKILL.md": "# A\n"})
    sources = {
        "core/src/mllc_core/bindings.py": binding_source(intake=("alpha", [])),
        "adapters/kiro/bindings.json": binding_source(intake=("ghost", [])),
        "adapters/copilot/bindings.json": binding_source(deploy=("alpha", ["phantom"])),
    }
    violations = lint_bindings(root, sources)
    assert rules_by_file(violations) == {
        ("adapters/kiro/bindings.json", MISSING_BOUND_SKILL),
        ("adapters/copilot/bindings.json", MISSING_BOUND_SKILL),
    }


def test_a_directory_without_a_skill_file_is_not_a_provisioned_skill(tmp_path):
    root = make_catalog(tmp_path, {"alpha/SKILL.md": "# A\n", "empty/notes.md": "x\n"})
    sources = {"adapters/kiro/bindings.json": binding_source(observe=("alpha", ["empty"]))}
    (violation,) = lint_bindings(root, sources)
    assert "empty" in violation.detail


# --- the real catalog -----------------------------------------------------


def test_real_catalog_is_green():
    violations = lint_catalog(REAL_CATALOG)
    assert violations == [], "\n" + "\n".join(str(v) for v in violations)


def test_real_bindings_name_only_provisioned_skills():
    sources = load_binding_sources(REPO_ROOT)
    assert "core/src/mllc_core/bindings.py" in sources
    for harness in ("kiro", "cursor", "copilot"):
        assert f"adapters/{harness}/bindings.json" in sources
    violations = lint_bindings(REAL_CATALOG, sources)
    assert violations == [], "\n" + "\n".join(str(v) for v in violations)


def test_real_catalog_has_no_exception_mechanism():
    import catalog_lint

    assert not hasattr(catalog_lint, "EXCEPTIONS")
    assert not (Path(__file__).parent / "catalog_exceptions.py").exists()
