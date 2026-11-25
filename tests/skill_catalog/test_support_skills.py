"""The support skills travel with the catalog; `jupyter-notebook` is gone.

Checked against the real shared source (`skills/`) and the reference bindings
each harness adapter ships (`adapters/*/bindings.json`).
"""

import json
import os
import re
from pathlib import Path

import pytest

from catalog_lint import VERBATIM_SKILLS

REPO_ROOT = Path(__file__).resolve().parents[2]
CATALOG = REPO_ROOT / "skills"
HARNESSES = ("kiro", "cursor", "copilot", "claude")

SUPPORT_SKILLS = (
    "s3-persistence-explorer",
    "data-explorer",
    "feature-builder",
    "feature-constructor",
)
ADOPTED = ("data-explorer", "feature-builder", "feature-constructor")
DROPPED = "jupyter-notebook"

UPSTREAM_DIR = Path(
    os.environ.get("MLLC_UPSTREAM_SKILLS", Path.home() / ".agents" / "skills")
)
_IGNORED_PARTS = {".git", ".pytest_cache", "__pycache__"}


def bindings_of(harness: str) -> dict:
    path = REPO_ROOT / "adapters" / harness / "bindings.json"
    return json.loads(path.read_text(encoding="utf-8"))["bindings"]


def bound_skills(bindings: dict) -> set[str]:
    return {
        skill
        for entry in bindings.values()
        for skill in [entry["nuclear"], *entry["support"]]
    }


def frontmatter_description(skill: str) -> str:
    text = (CATALOG / skill / "SKILL.md").read_text(encoding="utf-8")
    block = text.split("---", 2)[1]
    match = re.search(r"^description:\s*>?\s*\n?((?:[ \t]+.*\n?|\n)+|.*)", block, re.M)
    assert match, f"{skill} has no description in its frontmatter"
    return " ".join(match.group(1).split())


def files_under(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and not _IGNORED_PARTS & set(p.relative_to(root).parts)
    }


# --- the four skills live in the shared source -----------------------------


@pytest.mark.parametrize("skill", SUPPORT_SKILLS)
def test_support_skill_is_in_the_shared_source(skill):
    manifest = CATALOG / skill / "SKILL.md"
    assert manifest.is_file()
    assert f"name: {skill}" in manifest.read_text(encoding="utf-8")


# --- bindings --------------------------------------------------------------


@pytest.mark.parametrize("harness", HARNESSES)
def test_every_skill_a_binding_names_is_in_the_shared_source(harness):
    missing = sorted(s for s in bound_skills(bindings_of(harness)) if not (CATALOG / s / "SKILL.md").is_file())
    assert missing == []


@pytest.mark.parametrize("harness", HARNESSES)
def test_no_binding_names_jupyter_notebook(harness):
    assert DROPPED not in bound_skills(bindings_of(harness))


def test_jupyter_notebook_is_not_in_the_shared_source():
    assert not (CATALOG / DROPPED).exists()


def test_feature_constructor_supports_the_features_stage():
    for harness in HARNESSES:
        assert "feature-constructor" in bindings_of(harness)["features"]["support"]


def test_reference_bindings_match_across_harnesses_except_deploy_in_copilot():
    reference = bindings_of("kiro")
    assert bindings_of("cursor") == reference
    assert bindings_of("claude") == reference
    assert bindings_of("copilot") == {k: v for k, v in reference.items() if k != "deploy"}


# --- adopted skills ---------------------------------------------------------


@pytest.mark.parametrize("skill", ADOPTED)
def test_adopted_skill_is_not_exempt_from_any_lint_rule(skill):
    assert skill not in VERBATIM_SKILLS


@pytest.mark.parametrize("skill", ADOPTED)
def test_adopted_skill_description_is_in_english(skill):
    description = frontmatter_description(skill)
    assert description.isascii(), description
    spanish = {"el", "la", "los", "las", "para", "con", "una", "del", "que", "por", "desde", "de"}
    words = {w.lower() for w in re.findall(r"[A-Za-z]+", description)}
    assert not (spanish & words), sorted(spanish & words)


@pytest.mark.parametrize("skill", ADOPTED)
def test_adopted_skill_does_not_depend_on_jupyter_notebook(skill):
    for path in (CATALOG / skill).rglob("*.md"):
        assert DROPPED not in path.read_text(encoding="utf-8"), path


@pytest.mark.parametrize("skill", ADOPTED)
def test_adopted_skill_does_not_pick_its_own_output_paths(skill):
    # Where outputs go comes from the context, never from a default the skill invents.
    for path in (CATALOG / skill).rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        assert "feature_ideas/" not in text, path
        assert "<proyecto>" not in text, path


# --- verbatim copies --------------------------------------------------------


@pytest.mark.parametrize("skill", sorted(VERBATIM_SKILLS))
def test_verbatim_skill_is_identical_to_its_upstream_source(skill):
    upstream = UPSTREAM_DIR / skill
    if not upstream.is_dir():
        pytest.skip(f"upstream source not available at {upstream} (set MLLC_UPSTREAM_SKILLS)")
    assert files_under(CATALOG / skill) == files_under(upstream)
