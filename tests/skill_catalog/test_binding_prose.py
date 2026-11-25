"""The per-stage prose about recommended bindings matches the reference bindings.

Each harness surface (steering or stage skill) states a stage's recommended
bindings in one line; the glossary states the support skills of the cycle.
Both must name exactly what `adapters/<harness>/bindings.json` binds.
"""

import json
import re
from pathlib import Path

import pytest

from catalog_lint import VERBATIM_SKILLS

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESSES = ("kiro", "cursor", "copilot")
STAGES = ("intake", "understand", "observe", "features", "dataset", "model", "deploy")
BINDINGS_LINE = re.compile(r"^- \*\*Recommended bindings\*\*:(.*)$", re.M)
SKILL_TOKEN = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`")


def surface_path(harness: str, stage: str) -> Path:
    base = REPO_ROOT / "adapters" / harness
    if harness == "kiro":
        return base / "steering" / f"mllc-{stage}.md"
    return base / "skills" / f"mllc-{stage}" / "SKILL.md"


def bindings_of(harness: str) -> dict:
    path = REPO_ROOT / "adapters" / harness / "bindings.json"
    return json.loads(path.read_text(encoding="utf-8"))["bindings"]


def cases() -> list:
    return [
        pytest.param(harness, stage, id=f"{harness}-{stage}")
        for harness in HARNESSES
        for stage in bindings_of(harness)
    ]


@pytest.mark.parametrize(("harness", "stage"), cases())
def test_the_recommended_bindings_line_names_the_bound_skills(harness, stage):
    text = surface_path(harness, stage).read_text(encoding="utf-8")
    match = BINDINGS_LINE.search(text)
    assert match, f"{harness}/{stage} has no 'Recommended bindings' line"
    named = set(SKILL_TOKEN.findall(match.group(1)))
    entry = bindings_of(harness)[stage]
    assert entry["nuclear"] in named
    missing = [s for s in entry["support"] if s not in named]
    assert missing == [], f"{harness}/{stage} omits support skills {missing}"
    assert "jupyter-notebook" not in named


@pytest.mark.parametrize(("harness", "stage"), cases())
def test_the_bindings_line_names_how_the_nuclear_is_provisioned(harness, stage):
    text = surface_path(harness, stage).read_text(encoding="utf-8")
    line = BINDINGS_LINE.search(text).group(1)
    nuclear_clause = line.split("Support", 1)[0]
    if bindings_of(harness)[stage]["nuclear"] in VERBATIM_SKILLS:
        assert "verbatim" in nuclear_clause
        return
    # Intake's framing skill was written for MLLC, not adopted from a catalog.
    if stage != "intake":
        assert "adopted skill of MLLC's reference catalog" in nuclear_clause, (
            f"{harness}/{stage} does not call its nuclear an adopted skill"
        )
    assert not re.search(r"synced copy|verbatim", nuclear_clause, re.I), (
        f"{harness}/{stage} calls an adopted nuclear a synced or verbatim copy"
    )


@pytest.mark.parametrize("harness", HARNESSES)
def test_the_model_surface_names_spec_experiments_and_leaderboard(harness):
    text = surface_path(harness, "model").read_text(encoding="utf-8")
    assert not re.search(r"\blogs\b", text, re.I), f"{harness}/model mentions logs"
    assert "leaderboard" in text


def test_the_glossary_lists_the_support_skills_the_bindings_name():
    text = (REPO_ROOT / "CONTEXT.md").read_text(encoding="utf-8")
    line = next(
        (ln for ln in text.splitlines() if "son soportes del ciclo" in ln or "es soporte del ciclo" in ln),
        None,
    )
    assert line, "CONTEXT.md has no line listing the support skills of the cycle"
    named = set(SKILL_TOKEN.findall(line))
    support = {s for entry in bindings_of("kiro").values() for s in entry["support"]}
    assert support - {"athena-lake-explorer"} <= named, sorted(support - named)
    assert "jupyter-notebook" not in named


def catalog_section(harness: str) -> str:
    text = surface_path(harness, "metacontract").read_text(encoding="utf-8")
    return text.split("## The skill catalog and how it grows", 1)[1]


def test_the_catalog_section_reads_the_same_in_every_harness():
    sections = {harness: catalog_section(harness) for harness in HARNESSES}
    assert len(set(sections.values())) == 1, "the metacontract's catalog section differs across harnesses"


@pytest.mark.parametrize("harness", HARNESSES)
def test_the_metacontract_separates_adopted_skills_from_skills_bound_as_they_stand(harness):
    section = catalog_section(harness)
    assert not re.search(r"never written into", section, re.I), (
        f"{harness} metacontract claims alignment is never written into a catalog skill"
    )
    adopted = re.findall(r"^- \*\*Adopted skill\.\*\*.*$", section, re.M)
    bound = re.findall(r"^- \*\*Skill bound as it stands\.\*\*.*$", section, re.M)
    assert len(adopted) == 1 and len(bound) == 1, f"{harness} metacontract does not state both cases"
    adopted, bound = adopted[0], bound[0]
    assert "MLLC maintains" in adopted, "the adopted-skill case does not say MLLC maintains it"
    assert "written it for the flow" in adopted
    assert "closing" in adopted and "next stage" in adopted
    assert "verbatim" in bound and "Data Scientist" in bound
    assert "unchanged" in bound and "only in the engineered context" in bound
