"""The alpha report issue form is the canonical schema of an MLLC report.

These tests check the form file against GitHub's issue-forms schema and
against the fields a report must carry. They read the file the way GitHub
does (as YAML) and never create an issue.
"""

from pathlib import Path

import pytest
import yaml

from mllc_core.schema import STAGES

REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_DIR = REPO_ROOT / ".github" / "ISSUE_TEMPLATE"
FORM_PATH = TEMPLATE_DIR / "alpha-report.yml"

# Body element types GitHub accepts in an issue form.
VALID_BODY_TYPES = {"markdown", "textarea", "input", "dropdown", "checkboxes"}
# Top-level keys GitHub accepts in an issue form.
VALID_TOP_LEVEL_KEYS = {
    "name",
    "description",
    "body",
    "title",
    "labels",
    "assignees",
    "projects",
    "type",
}
FIELD_IDS = ["what", "version", "harness", "stage", "evidence"]


@pytest.fixture(scope="module")
def form() -> dict:
    return yaml.safe_load(FORM_PATH.read_text(encoding="utf-8"))


def _inputs(form: dict) -> list[dict]:
    return [e for e in form["body"] if e["type"] != "markdown"]


def test_form_has_required_top_level_keys(form):
    assert isinstance(form["name"], str) and form["name"].strip()
    assert isinstance(form["description"], str) and form["description"].strip()
    assert isinstance(form["body"], list) and form["body"]
    assert set(form) <= VALID_TOP_LEVEL_KEYS


def test_form_applies_alpha_feedback_and_needs_triage_labels(form):
    assert form["labels"] == ["alpha-feedback", "needs-triage"]


def test_every_body_element_has_a_valid_type_and_shape(form):
    for element in form["body"]:
        assert element["type"] in VALID_BODY_TYPES
        attributes = element["attributes"]
        if element["type"] == "markdown":
            assert attributes["value"].strip()
            assert "id" not in element or element["id"]
            continue
        assert attributes["label"].strip()
        if element["type"] == "dropdown":
            options = attributes["options"]
            assert options and len(set(options)) == len(options)


def test_input_ids_are_unique_and_valid(form):
    ids = [e["id"] for e in _inputs(form)]
    assert len(ids) == len(set(ids))
    for field_id in ids:
        assert field_id.replace("_", "").replace("-", "").isalnum()


def test_form_carries_the_report_fields(form):
    assert [e["id"] for e in _inputs(form)] == FIELD_IDS


def test_only_the_free_text_account_is_required(form):
    for element in _inputs(form):
        required = element.get("validations", {}).get("required", False)
        assert required is (element["id"] == "what"), element["id"]


def test_harness_dropdown_offers_kiro_and_cursor(form):
    harness = next(e for e in _inputs(form) if e["id"] == "harness")
    assert harness["type"] == "dropdown"
    assert harness["attributes"]["options"] == ["Kiro", "Cursor"]


def test_stage_dropdown_covers_every_pipeline_stage(form):
    stage = next(e for e in _inputs(form) if e["id"] == "stage")
    assert stage["type"] == "dropdown"
    options = stage["attributes"]["options"]
    for name in STAGES:
        assert name in options
    # A report can come from outside any stage (router, installation).
    assert len(options) > len(STAGES)


def test_free_text_fields_are_textareas(form):
    by_id = {e["id"]: e for e in _inputs(form)}
    for field_id in ("what", "evidence"):
        assert by_id[field_id]["type"] == "textarea"
    assert by_id["version"]["type"] == "input"


def test_form_is_named_as_the_alpha_report(form):
    assert form["name"] == "Reporte de alpha"
