"""`ml-modeling-lab` as an adopted skill: scripts and reports, stage location, delegated selection.

Checked through the shared source (`skills/`) and the lint's public entry point.
"""

import re
from pathlib import Path

from catalog_lint import VERBATIM_SKILLS, lint_catalog

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / "skills" / "ml-modeling-lab"
SKILL = SKILL_DIR / "SKILL.md"


def body() -> str:
    return SKILL.read_text(encoding="utf-8")


def whole_skill() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(SKILL_DIR.rglob("*.md")))


def section(title_prefix: str) -> str:
    """The text under the first `## ` heading starting with `title_prefix`."""
    match = re.search(
        rf"^## {re.escape(title_prefix)}[^\n]*\n(.*?)(?=^## |\Z)", body(), re.S | re.M
    )
    assert match, f"SKILL.md has no '## {title_prefix}…' section"
    return " ".join(match.group(1).split())


def frontmatter_description() -> str:
    block = re.match(r"---\n(.*?)\n---\n", body(), re.S)
    assert block, "SKILL.md has no frontmatter"
    match = re.search(r"^description:\s*>?\s*\n?((?:[ \t]+.*\n?|\n)+|.*)", block.group(1), re.M)
    assert match
    return " ".join(match.group(1).split())


# --- hygiene -----------------------------------------------------------------


def test_the_skill_is_not_exempt_from_any_lint_rule():
    assert "ml-modeling-lab" not in VERBATIM_SKILLS
    own = [v for v in lint_catalog(REPO_ROOT / "skills") if v.file.startswith("skills/ml-modeling-lab/")]
    assert own == [], [str(v) for v in own]


def test_the_description_is_in_english():
    description = frontmatter_description()
    assert description.isascii(), description
    spanish = {"el", "la", "los", "las", "para", "con", "una", "del", "que", "por", "desde", "de"}
    words = {w.lower() for w in re.findall(r"[A-Za-z]+", description)}
    assert not (spanish & words), sorted(spanish & words)


# --- scripts and reports, not notebooks --------------------------------------


def test_the_skill_works_with_scripts_and_reports_not_notebooks():
    text = whole_skill()
    assert "jupyter-notebook" not in text
    assert ".ipynb" not in text
    # `notebook-report` is the optional report skill; no other notebook is a medium of work.
    without_report_skill = text.replace("notebook-report", "")
    assert "notebook" not in without_report_skill.lower()
    assert ".py" in text
    assert "notebook-report" in body()


# --- the stage location, not a fixed path ------------------------------------


def test_experiments_live_under_the_stage_location():
    text = whole_skill()
    assert "attachments/" not in text
    assert "artifact_location" in body()
    assert "scratch/" in body()
    assert "<location>/experiments/" in body()


def test_the_dataset_revision_comes_from_the_context():
    text = section("0.").lower()
    assert "context" in text
    assert "dataset_contract.md" in text
    assert "inspect" in text


# --- predictive selection, delegated and recorded as an experiment -----------


def test_predictive_selection_is_a_first_class_step_delegated_to_feature_selection():
    text = section("6. Predictive feature selection").lower()
    assert "feature-selection" in text
    for piece in ("matrix revision", "search scheme", "current leader", "primary metric"):
        assert piece in text, piece


def test_the_selection_is_recorded_as_an_experiment_of_the_lineage():
    text = section("6. Predictive feature selection").lower()
    assert "base = current leader" in text
    assert "diff = feature set" in text
    assert "one evaluation against the untouched arbiter" in text


# --- closing: present the leader, do not close the stage ---------------------


def test_the_closing_presents_the_leader_against_the_spec_without_closing_the_stage():
    text = section("8. Presenting the leader").lower()
    assert "current leader" in text
    assert "good enough" in text
    assert "does not declare the stage closed" in text
    whole = whole_skill().lower()
    assert "the skill is done" not in whole
    assert "sagemaker-mlops-pipeline" not in whole
