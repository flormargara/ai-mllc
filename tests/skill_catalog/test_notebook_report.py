"""The `notebook-report` support skill: present, clean, optional, and bound.

Checked through the shared source (`skills/`), the lint's public entry point and
the reference binding files each harness ships.
"""

import json
import re
from pathlib import Path

import pytest

from catalog_lint import lint_catalog

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / "skills" / "notebook-report"
TEMPLATE = SKILL_DIR / "assets" / "report-template.md"
BINDING_FILES = sorted((REPO_ROOT / "adapters").glob("*/bindings.json"))
STAGES_WITH_REPORT = ("observe", "features", "dataset", "model")
STAGES_WITHOUT_REPORT = ("intake", "understand", "deploy")


def frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    block = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert block, f"{path} has no frontmatter"
    fields: dict[str, str] = {}
    key = None
    for line in block.group(1).splitlines():
        match = re.match(r"^([a-z-]+):\s*(.*)$", line)
        if match:
            key = match.group(1)
            fields[key] = match.group(2).lstrip(">").strip()
        elif key:
            fields[key] += " " + line.strip()
    return fields


def test_the_skill_is_in_the_shared_source_with_a_template():
    assert (SKILL_DIR / "SKILL.md").is_file()
    assert TEMPLATE.is_file()
    fields = frontmatter(SKILL_DIR / "SKILL.md")
    assert fields["name"] == "notebook-report"
    assert fields["description"].isascii()


def test_the_skill_is_not_exempt_from_any_lint_rule():
    own = [v for v in lint_catalog(REPO_ROOT / "skills") if v.file.startswith("skills/notebook-report/")]
    assert own == [], [str(v) for v in own]


def test_the_skill_never_names_a_location_of_its_own():
    # The place to write comes from the context or from the invoking skill; the
    # skill and its template carry no artifact root, no stage folder, no path.
    for path in (SKILL_DIR / "SKILL.md", TEMPLATE):
        text = path.read_text(encoding="utf-8")
        assert "mllc-artifacts" not in text, path
    assert "artifact_location" in (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")


def test_the_template_images_are_files_beside_the_report():
    # The panel draws images that are files of the project, read relative to the
    # report: no URL, no absolute path, no inline data.
    refs = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", TEMPLATE.read_text(encoding="utf-8"))
    assert refs, "the template shows how a plot is embedded"
    for ref in refs:
        assert not re.match(r"^([a-z]+:|/|\\)", ref, re.I), ref
        assert ".." not in ref.split("/"), ref


def test_the_template_is_not_executable():
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "```" in text, "the template shows how code is summarised"
    assert "<script" not in text.lower()


def test_the_skill_is_presented_as_optional():
    body = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").lower()
    assert "opcional" in body
    assert "ninguna etapa lo exige" in body


@pytest.mark.parametrize("path", BINDING_FILES, ids=lambda p: p.parent.name)
def test_reference_bindings_list_the_report_skill_as_support(path):
    bindings = json.loads(path.read_text(encoding="utf-8"))["bindings"]
    for stage in STAGES_WITH_REPORT:
        assert "notebook-report" in bindings[stage]["support"], (path, stage)
    for stage in STAGES_WITHOUT_REPORT:
        if stage in bindings:
            assert "notebook-report" not in bindings[stage]["support"], (path, stage)
            assert bindings[stage]["nuclear"] != "notebook-report"
