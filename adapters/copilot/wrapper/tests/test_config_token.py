"""The /mllc-config token: administer the project's configuration conversationally.

``/mllc-config`` is a support token, not a stage. It shows the effective
configuration, changes a stage's binding through ``mllc-core config
set-binding``, and edits the prose parts (golden rule catalog, local
constitution) with the Data Scientist: draft, show the diff, wait for
confirmation, edit, validate. Configuration is project data, so nothing here
reaches the journal and the tracking panel is not involved.

The token hands the core this harness's own paths — the configuration
directory, the skills directory and the local constitution — because the
core knows no harness layout.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from mllc_core.cli import main as core

from mllc_copilot.provision import main

ADAPTER_DIR = Path(__file__).resolve().parents[2]

CONFIG_DIR = ".github"
SKILLS_DIR = ".github/skills"
CONSTITUTION = ".github/instructions/mllc-constitution-local.instructions.md"
CATALOG = ".github/mllc-golden-rules.md"
BINDINGS = ".github/mllc-bindings.json"
TOKEN_PATH = ".github/skills/mllc-config/SKILL.md"

PROVENANCE = re.compile(r"\bADR\b|ADR-\d|#\d+|\balpha\b|\bticket\b", re.I)


def _activate(project: Path) -> int:
    return main(["--source", str(ADAPTER_DIR), "--target", str(project)])


def _token(project: Path) -> str:
    return (project / TOKEN_PATH).read_text(encoding="utf-8")


def test_the_token_is_provisioned(project: Path) -> None:
    assert _activate(project) == 0
    assert (project / TOKEN_PATH).is_file()
    assert "# /mllc-config" in _token(project)


def test_the_token_offers_show_validate_and_set_binding(project: Path) -> None:
    _activate(project)
    token = _token(project)
    for command in ("config show", "config validate", "config set-binding"):
        assert f"mllc-core {command}" in token, command


def test_every_core_call_carries_this_harness_own_paths(project: Path) -> None:
    _activate(project)
    token = _token(project)
    calls = [line for line in token.splitlines() if "mllc-core config" in line]
    assert calls
    for line in calls:
        assert f"--config-dir {CONFIG_DIR}" in line, line
        assert f"--skills-dir {SKILLS_DIR}" in line, line
        assert f"--constitution-file {CONSTITUTION}" in line, line


def test_the_token_names_the_files_it_may_edit(project: Path) -> None:
    _activate(project)
    token = _token(project)
    assert CATALOG in token
    assert CONSTITUTION in token


def test_the_token_describes_the_prose_flow_in_order(project: Path) -> None:
    _activate(project)
    flow = [
        line.lower()
        for line in _token(project).splitlines()
        if "draft" in line.lower() and "diff" in line.lower()
    ]
    assert flow, "one line must lay out the prose flow"
    steps = ["draft", "diff", "confirm", "edit", "config validate"]
    for line in flow:
        positions = [line.index(step) for step in steps]
        assert positions == sorted(positions), line


def test_the_token_says_a_new_rule_version_replaces_the_older_one(project: Path) -> None:
    _activate(project)
    token = _token(project)
    assert re.search(r"new version[^\n]*replaces[^\n]*older", token, re.I)
    assert re.search(r"older[^\n]*(history)[^\n]*delet|delet[^\n]*history", token, re.I)


def test_the_token_warns_that_raising_a_version_without_promoting_unblocks(
    project: Path,
) -> None:
    _activate(project)
    lines = [
        line.lower()
        for line in _token(project).splitlines()
        if "without promoting" in line.lower()
    ]
    assert lines, "one line must warn about raising a version without promoting"
    for word in ("draft", "suggestion", "block", "promotes"):
        assert any(word in line for line in lines), word


def test_the_binding_is_changed_only_through_set_binding(project: Path) -> None:
    _activate(project)
    token = _token(project)
    assert "set-binding" in token
    assert re.search(r"binding[^\n]*(never|only)[^\n]*", token, re.I)


def test_the_token_never_instructs_editing_state_or_the_panel(project: Path) -> None:
    _activate(project)
    token = _token(project)
    for line in token.splitlines():
        if re.search(r"\.mllc|panel|\bUI\b|journal", line, re.I):
            assert re.search(r"\b(never|not|no)\b", line, re.I), line
    for forbidden in ("record-result", "mllc-core decide", "initialize"):
        assert forbidden not in token, forbidden


def test_the_token_carries_no_development_provenance(project: Path) -> None:
    _activate(project)
    assert not PROVENANCE.search(_token(project))


def test_the_token_is_provisioned_again_without_touching_project_configuration(
    project: Path,
) -> None:
    _activate(project)
    catalog = project / CATALOG
    catalog.write_text("# my rules\n", encoding="utf-8")
    _activate(project)
    assert catalog.read_text(encoding="utf-8") == "# my rules\n"
    assert (project / TOKEN_PATH).is_file()


def _core_config(project: Path, command: str, capsys) -> tuple[int, dict]:
    """Run a config command with exactly the paths the token passes."""
    code = core(
        [
            "config",
            command,
            "--config-dir", str(project / CONFIG_DIR),
            "--skills-dir", str(project / SKILLS_DIR),
            "--constitution-file", str(project / CONSTITUTION),
        ]
    )
    return code, json.loads(capsys.readouterr().out)


def test_the_provisioned_project_validates_with_the_paths_the_token_passes(
    project: Path, capsys
) -> None:
    _activate(project)
    capsys.readouterr()

    code, out = _core_config(project, "validate", capsys)

    assert code == 0, out
    assert out["skills_checked"] is True
    assert out["rules"] >= 1


def test_show_finds_the_provisioned_binding_catalog_and_constitution(
    project: Path, capsys
) -> None:
    _activate(project)
    capsys.readouterr()

    code, out = _core_config(project, "show", capsys)

    assert code == 0, out
    assert out["binding"]["path"] == str(project / BINDINGS)
    assert out["catalog"]["path"] == str(project / CATALOG)
    assert out["constitution"] == {"path": str(project / CONSTITUTION), "exists": True}
