"""The /mllc-issue support token and the shared report destination.

``/mllc-issue`` is a support token, not a stage: it drafts a report
about MLLC from the agent, shows it in full, and publishes it only on explicit
confirmation. It reads state through ``inspect`` and never writes ``.mllc/``.

Where the report goes is defined once, in a file shared by every harness
adapter (``adapters/issue-destination.json``), which names the destination
repository and the issue form whose fields and labels the report follows.
The provisioner reads that file and the form from the checkout and renders the
values into the token; nothing in the Cursor adapter tree carries them.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from mllc_cursor.provision import (
    CURSOR_SKILLS_DIR,
    main,
    read_report_destination,
)

ADAPTER_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = ADAPTER_DIR.parents[1]
SHARED_DESTINATION = REPO_ROOT / "adapters" / "issue-destination.json"
TOKEN_SOURCE = ADAPTER_DIR / "skills" / "mllc-issue" / "SKILL.md"

PROVENANCE = re.compile(r"\bADR\b|ADR-\d|#\d+|\balpha\b|\bticket\b", re.I)


def _activate(project: Path, *extra: str) -> int:
    return main(["--source", str(ADAPTER_DIR), "--target", str(project), *extra])


def _rendered_token(project: Path) -> str:
    return (project / CURSOR_SKILLS_DIR / "mllc-issue" / "SKILL.md").read_text(
        encoding="utf-8"
    )


def _form_fields(form: Path) -> list[tuple[str, str]]:
    """(id, label) of every input field in the issue form, in order."""
    text = form.read_text(encoding="utf-8")
    return re.findall(r"^\s+id: (\S+)\n\s+attributes:\n\s+label: (.+)$", text, re.M)


# --- the shared destination -------------------------------------------------


def test_the_destination_is_one_shared_file_naming_the_repo_and_the_form() -> None:
    destination = json.loads(SHARED_DESTINATION.read_text(encoding="utf-8"))
    assert destination["repo"] == "itti-data/pr-ai-mllc"
    assert (REPO_ROOT / destination["form"]).is_file()


def test_reading_the_destination_takes_the_labels_from_the_form(tmp_path: Path) -> None:
    form = tmp_path / ".github" / "ISSUE_TEMPLATE" / "report.yml"
    form.parent.mkdir(parents=True)
    form.write_text(
        "name: Report\nlabels:\n  - triage-me\n  - from-agent\nbody:\n  - type: markdown\n",
        encoding="utf-8",
    )
    shared = tmp_path / "adapters" / "issue-destination.json"
    shared.parent.mkdir()
    shared.write_text(
        json.dumps({"repo": "acme/widgets", "form": ".github/ISSUE_TEMPLATE/report.yml"}),
        encoding="utf-8",
    )

    destination = read_report_destination(shared)

    assert destination.repo == "acme/widgets"
    assert destination.form == "report.yml"
    assert destination.labels == ("triage-me", "from-agent")


def test_the_real_destination_resolves_the_report_form_labels() -> None:
    destination = read_report_destination(SHARED_DESTINATION)
    assert destination.labels == ("alpha-feedback", "needs-triage")
    assert destination.form == "alpha-report.yml"


def test_the_destination_is_not_duplicated_in_the_cursor_adapter_tree() -> None:
    # Only these tests may name the destination, as expected values; every
    # file the adapter ships or runs takes it from the shared file.
    repo = json.loads(SHARED_DESTINATION.read_text(encoding="utf-8"))["repo"]
    tests_dir = Path(__file__).resolve().parent
    offenders = [
        path.relative_to(ADAPTER_DIR)
        for path in ADAPTER_DIR.rglob("*")
        if path.is_file()
        and tests_dir not in path.parents
        and not {"__pycache__", ".pytest_cache"} & set(path.parts)
        and ".egg-info" not in str(path)
        and repo in path.read_text(encoding="utf-8", errors="ignore")
    ]
    assert offenders == [], f"the report destination is duplicated in {offenders}"


def test_activation_stops_when_the_destination_is_missing(project: Path, tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as stopped:
        _activate(project, "--report-destination", str(tmp_path / "missing.json"))
    assert stopped.value.code != 0


# --- the rendered token -----------------------------------------------------


def test_activation_renders_the_destination_into_the_token(project: Path) -> None:
    assert _activate(project) == 0
    text = _rendered_token(project)

    assert "{{" not in text, "a destination placeholder was left unrendered"
    assert "gh issue create --repo itti-data/pr-ai-mllc" in text
    assert "--label alpha-feedback,needs-triage" in text
    assert "https://github.com/itti-data/pr-ai-mllc/issues/new?template=alpha-report.yml" in text


def test_the_token_is_an_invocable_skill(project: Path) -> None:
    _activate(project)
    body = _rendered_token(project)

    frontmatter = body.split("---", 2)[1]
    assert "name: mllc-issue" in frontmatter
    assert "description:" in frontmatter
    assert "# /mllc-issue" in body


def test_the_token_drafts_every_field_of_the_report_form(project: Path) -> None:
    _activate(project)
    text = _rendered_token(project)
    form = REPO_ROOT / json.loads(SHARED_DESTINATION.read_text(encoding="utf-8"))["form"]

    fields = _form_fields(form)
    assert [field_id for field_id, _ in fields] == [
        "what", "version", "harness", "stage", "evidence",
    ]
    for field_id, label in fields:
        assert f"`{field_id}`" in text, f"the token does not prefill {field_id}"
        assert f"### {label}" in text, f"the draft has no section for {label!r}"


def test_the_token_gathers_the_report_metadata_as_cursor(project: Path) -> None:
    _activate(project)
    text = _rendered_token(project)

    assert ".cursor/mllc-version" in text
    assert "mllc-core inspect" in text
    assert "mllc-core --version" in text
    assert "harness=Cursor" in text
    assert re.search(r"^\s*Cursor$", text, re.M), "the draft's Harness section is not Cursor"
    assert "last_seq" in text
    assert "python3 --version" in text
    assert "uname" in text
    assert "Kiro" not in text and "mllc-kiro" not in text


def test_the_token_only_reads_state(project: Path) -> None:
    _activate(project)
    text = _rendered_token(project)

    for mutation in ("record-result", "decide", "initialize", "evaluate-golden-rule"):
        assert mutation not in text, f"the support token mentions {mutation}"
    assert re.search(r"never writes? (to |under )?`\.mllc/`", text)


def test_the_token_publishes_only_after_explicit_confirmation(project: Path) -> None:
    _activate(project)
    text = _rendered_token(project)

    assert re.search(r"show[^.\n]*draft[^.\n]*in full", text, re.I)
    assert re.search(r"explicit[^.\n]*confirm", text, re.I)
    assert "gh auth status" in text


def test_the_token_text_carries_no_development_provenance(project: Path) -> None:
    assert not PROVENANCE.search(TOKEN_SOURCE.read_text(encoding="utf-8"))

    # Rendered, the token carries the form's own data (its file name and its
    # labels); everything else stays free of process vocabulary.
    _activate(project)
    destination = read_report_destination(SHARED_DESTINATION)
    text = _rendered_token(project)
    for value in (destination.form, *destination.labels):
        text = text.replace(value, "")
    assert not PROVENANCE.search(text)


def test_the_persona_points_to_the_support_token(project: Path) -> None:
    _activate(project)
    agent = (project / ".cursor" / "rules" / "mllc-agent.mdc").read_text(encoding="utf-8")

    assert "/mllc-issue" in agent
    assert not PROVENANCE.search(agent)
