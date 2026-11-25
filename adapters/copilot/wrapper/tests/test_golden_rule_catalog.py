"""The reference golden rule catalog is seeded once into the Copilot project.

The catalog is project data: provisioning seeds it in the harness
configuration directory the first time, never overwrites an edit, and the
core finds it there without a ``--catalog-path``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from mllc_core.cli import main as core_main
from mllc_copilot.provision import COPILOT_GOLDEN_RULES_PATH, main

ADAPTER_DIR = Path(__file__).resolve().parents[2]


def _activate(project: Path) -> int:
    return main(["--source", str(ADAPTER_DIR), "--target", str(project)])


def test_the_catalog_lives_in_the_harness_configuration_directory() -> None:
    assert COPILOT_GOLDEN_RULES_PATH == ".github/mllc-golden-rules.md"


def test_activation_seeds_the_reference_catalog(tmp_path: Path) -> None:
    project = tmp_path / "project"
    assert _activate(project) == 0
    seeded = (project / COPILOT_GOLDEN_RULES_PATH).read_text(encoding="utf-8")
    assert seeded == (ADAPTER_DIR.parent / "golden-rules.md").read_text(encoding="utf-8")


def test_reprovisioning_never_overwrites_the_projects_catalog(tmp_path: Path) -> None:
    project = tmp_path / "project"
    _activate(project)
    catalog = project / COPILOT_GOLDEN_RULES_PATH
    catalog.write_text("# Edited by the Data Scientist\n", encoding="utf-8")

    _activate(project)

    assert catalog.read_text(encoding="utf-8") == "# Edited by the Data Scientist\n"


def test_the_core_finds_the_seeded_catalog_from_the_config_dir(
    tmp_path: Path, capsys
) -> None:
    project = tmp_path / "project"
    _activate(project)
    capsys.readouterr()

    cwd = os.getcwd()
    os.chdir(project)
    try:
        assert core_main(["initialize"]) == 0
        capsys.readouterr()
        argv = ["compose-context", "--stage", "model", "--config-dir", ".github"]
        assert core_main(argv) == 0
    finally:
        os.chdir(cwd)
    rules = json.loads(capsys.readouterr().out)["effective_golden_rules"]

    assert rules, "the seeded catalog yields rules for the model stage"
    assert {r["status"] for r in rules} == {"draft"}
    assert {r["effective_force"] for r in rules} == {"sugerencia"}
    assert all(r["statement"] for r in rules)
