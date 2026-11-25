"""`feature-engineer` as an adopted skill: lint-clean, real data-explorer modes, MLLC contour.

Checked through the shared source (`skills/`) and the lint's public entry point.
The methodology itself is prose and is reviewed by reading, not here.
"""

import re
from pathlib import Path

from catalog_lint import VERBATIM_SKILLS, lint_catalog

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILLS = REPO_ROOT / "skills"
SKILL_DIR = SKILLS / "feature-engineer"
EXPLORER_SKILL = SKILLS / "data-explorer" / "SKILL.md"


def whole_skill() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(SKILL_DIR.rglob("*.md")))


def frontmatter_description() -> str:
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    block = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert block, "SKILL.md has no frontmatter"
    match = re.search(r"^description:\s*>?\s*\n?((?:[ \t]+.*\n?|\n)+|.*)", block.group(1), re.M)
    assert match
    return " ".join(match.group(1).split())


def explorer_modes() -> set[str]:
    """Modes declared in the mode table of data-explorer (first column, in bold)."""
    text = EXPLORER_SKILL.read_text(encoding="utf-8")
    return set(re.findall(r"^\| \*\*([A-Z]+)\*\* \|", text, re.M))


def test_the_skill_is_not_exempt_from_any_lint_rule():
    assert "feature-engineer" not in VERBATIM_SKILLS
    own = [v for v in lint_catalog(SKILLS) if v.file.startswith("skills/feature-engineer/")]
    assert own == [], [str(v) for v in own]


def test_the_description_is_in_english():
    description = frontmatter_description()
    assert description.isascii(), description
    spanish = {"el", "la", "los", "las", "para", "con", "una", "del", "que", "por", "desde", "de"}
    words = {w.lower() for w in re.findall(r"[A-Za-z]+", description)}
    assert not (spanish & words), sorted(spanish & words)


def test_delegations_name_only_modes_data_explorer_has():
    modes = explorer_modes()
    assert modes == {"QUICK", "INVESTIGATION"}, modes
    text = whole_skill()
    named = set(re.findall(r"\b(QUICK|INVESTIGATION|AGENT|SCOUT)\b(?!\.md)", text))
    assert named, "the skill names no data-explorer mode"
    assert named <= modes, sorted(named - modes)
    # The old interface: a scout mode and a notebook driven by query_from_file().
    for stale in ("scout mode", "query_from_file", "read_notebook_cell_output"):
        assert stale not in text, stale
    assert not re.search(r"notebook(?!-report)", text), "notebooks are not part of this skill"


def test_upstream_inputs_come_from_the_context_not_from_the_project():
    text = whole_skill()
    assert "artifact_refs" in text
    assert "AGENTS.md" not in text
    for search in ("glob", "`find`", "`rg`"):
        assert search not in text, search


def test_the_skill_writes_where_the_context_says():
    text = whole_skill()
    assert "artifact_location" in text
    assert "scratch/" in text
    assert "<proyecto>" not in text
    assert "jupyter-notebook" not in text


def test_the_stage_closes_with_target_free_feature_selection():
    text = whole_skill()
    assert "feature-selection" in text
    assert "sin target" in text


def test_the_working_artifacts_stay_as_referenced_outputs():
    text = whole_skill()
    for artifact in ("SOURCES.md", "FEATURE_CATALOG.md"):
        assert artifact in text, artifact
