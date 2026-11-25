"""``config show``, ``config validate`` and ``config set-binding``, through the CLI.

The project's configuration (binding, golden rule catalog, local
constitution) is data the harness adapter points the core at. These
commands read and change it deterministically; they never touch the
journal.
"""

from __future__ import annotations

import json
from pathlib import Path

from mllc_core.bindings import DEFAULT_BINDINGS
from mllc_core.cli import main

CATALOG = """# Golden rules

## no-credentials (v1)

- fuerza: bloqueante
- etapa: dataset
- mecanismo: check_determinista
- estado: active

No credentials appear in any artifact.
"""


def _run(capsys, argv):
    code = main(argv)
    return code, json.loads(capsys.readouterr().out)


def _skill(skills_dir: Path, name: str) -> None:
    (skills_dir / name).mkdir(parents=True, exist_ok=True)
    (skills_dir / name / "SKILL.md").write_text(f"# {name}\n", encoding="utf-8")


def _bound_skills(bindings: dict) -> set[str]:
    names: set[str] = set()
    for entry in bindings.values():
        names.add(entry["nuclear"])
        names.update(entry["support"])
    return names


def _project(tmp_path: Path, bindings: dict | None = None, *, skills=None):
    """A harness config dir with a binding file, and a skills dir."""
    config_dir = tmp_path / "cfg"
    skills_dir = tmp_path / "skills"
    config_dir.mkdir()
    skills_dir.mkdir()
    bindings = DEFAULT_BINDINGS if bindings is None else bindings
    (config_dir / "mllc-bindings.json").write_text(
        json.dumps({"bindings": bindings}), encoding="utf-8"
    )
    for name in _bound_skills(bindings) if skills is None else skills:
        _skill(skills_dir, name)
    return config_dir, skills_dir


def _flags(config_dir: Path, skills_dir: Path | None = None, *extra: str):
    flags = ["--config-dir", str(config_dir)]
    if skills_dir is not None:
        flags += ["--skills-dir", str(skills_dir)]
    return [*flags, *extra]


def _journal_files(tmp_path: Path) -> list[str]:
    root = tmp_path / ".mllc"
    return sorted(str(p) for p in root.rglob("*")) if root.exists() else []


# --- config show -------------------------------------------------------------


def test_show_returns_the_effective_binding_the_catalog_and_the_constitution(
    tmp_path, capsys
):
    config_dir, skills_dir = _project(tmp_path)
    (config_dir / "mllc-golden-rules.md").write_text(CATALOG, encoding="utf-8")
    constitution = tmp_path / "local-constitution.md"
    constitution.write_text("# local\n", encoding="utf-8")

    code, out = _run(
        capsys,
        ["config", "show", *_flags(config_dir, skills_dir),
         "--constitution-file", str(constitution)],
    )

    assert code == 0, out
    assert out["binding"]["path"] == str(config_dir / "mllc-bindings.json")
    assert out["binding"]["stages"]["model"]["nuclear"] == "ml-modeling-lab"
    assert set(out["binding"]["stages"]) == set(DEFAULT_BINDINGS)
    assert out["catalog"]["path"] == str(config_dir / "mllc-golden-rules.md")
    [rule] = out["catalog"]["rules"]
    assert rule["id"] == "no-credentials"
    assert rule["statement"] == "No credentials appear in any artifact."
    assert out["constitution"] == {"path": str(constitution), "exists": True}


def test_show_reflects_a_project_override_of_one_stage(tmp_path, capsys):
    bindings = {**DEFAULT_BINDINGS, "model": {
        "capabilities": ["run-experiments"], "nuclear": "my-lab", "support": []}}
    config_dir, skills_dir = _project(tmp_path, bindings)

    _, out = _run(capsys, ["config", "show", *_flags(config_dir, skills_dir)])

    assert out["binding"]["stages"]["model"]["nuclear"] == "my-lab"


def test_show_without_a_config_dir_reports_the_reference_defaults_and_no_files(
    tmp_path, capsys
):
    code, out = _run(capsys, ["config", "show"])

    assert code == 0, out
    assert out["binding"]["path"] is None
    assert out["binding"]["stages"]["intake"]["nuclear"] == "frame-initiative"
    assert out["catalog"] == {"path": None, "rules": []}
    assert out["constitution"] == {"path": None, "exists": False}


def test_show_names_a_constitution_that_is_not_there_yet(tmp_path, capsys):
    config_dir, _ = _project(tmp_path)
    missing = tmp_path / "nope.md"

    _, out = _run(
        capsys, ["config", "show", *_flags(config_dir), "--constitution-file", str(missing)]
    )

    assert out["constitution"] == {"path": str(missing), "exists": False}


# --- config validate ---------------------------------------------------------


def test_validate_passes_a_sound_configuration(tmp_path, capsys):
    config_dir, skills_dir = _project(tmp_path)
    (config_dir / "mllc-golden-rules.md").write_text(CATALOG, encoding="utf-8")

    code, out = _run(capsys, ["config", "validate", *_flags(config_dir, skills_dir)])

    assert code == 0, out
    assert out["valid"] is True
    assert out["skills_checked"] is True


def test_validate_fails_naming_the_stage_and_the_missing_skill(tmp_path, capsys):
    bindings = {**DEFAULT_BINDINGS, "model": {
        "capabilities": ["run-experiments"], "nuclear": "ml-modeling-lab",
        "support": ["ghost-skill"]}}
    config_dir, skills_dir = _project(tmp_path, bindings, skills=_bound_skills(DEFAULT_BINDINGS))

    code, out = _run(capsys, ["config", "validate", *_flags(config_dir, skills_dir)])

    assert code == 1
    assert out["error"] == "validation_error"
    assert "model" in out["message"] and "ghost-skill" in out["message"]
    assert {"stage": "model", "skill": "ghost-skill"}.items() <= out["details"]["problems"][0].items()


def test_validate_reports_every_missing_skill(tmp_path, capsys):
    config_dir, skills_dir = _project(tmp_path, skills=[])

    code, out = _run(capsys, ["config", "validate", *_flags(config_dir, skills_dir)])

    assert code == 1
    missing = {(p["stage"], p["skill"]) for p in out["details"]["problems"]}
    assert ("intake", "frame-initiative") in missing
    assert ("model", "ml-modeling-lab") in missing


def test_a_skill_folder_without_a_manifest_does_not_exist(tmp_path, capsys):
    config_dir, skills_dir = _project(tmp_path)
    (skills_dir / "frame-initiative" / "SKILL.md").unlink()

    code, out = _run(capsys, ["config", "validate", *_flags(config_dir, skills_dir)])

    assert code == 1
    assert "frame-initiative" in out["message"]


def test_validate_fails_on_a_malformed_catalog_naming_the_rule(tmp_path, capsys):
    config_dir, skills_dir = _project(tmp_path)
    (config_dir / "mllc-golden-rules.md").write_text(
        CATALOG.replace("- fuerza: bloqueante\n", ""), encoding="utf-8"
    )

    code, out = _run(capsys, ["config", "validate", *_flags(config_dir, skills_dir)])

    assert code == 1
    assert "no-credentials" in out["message"]
    assert out["details"]["problems"][0]["area"] == "catalog"


def _section(rule_id: str, *, fuerza="alerta", etapa="model", version="1") -> str:
    return (
        f"## {rule_id} (v{version})\n\n- fuerza: {fuerza}\n- etapa: {etapa}\n"
        "- mecanismo: atestacion\n- estado: active\n\nA rule statement.\n\n"
    )


def _catalog_problems(tmp_path, capsys, *sections: str):
    config_dir, skills_dir = _project(tmp_path)
    (config_dir / "mllc-golden-rules.md").write_text(
        "# Golden rules\n\n" + "".join(sections), encoding="utf-8"
    )
    code, out = _run(capsys, ["config", "validate", *_flags(config_dir, skills_dir)])
    assert code == 1, out
    return out, [p for p in out["details"]["problems"] if p["area"] == "catalog"]


def test_validate_reports_every_invalid_catalog_section_in_one_pass(tmp_path, capsys):
    out, problems = _catalog_problems(
        tmp_path,
        capsys,
        _section("bad-a", fuerza="muy-fuerte"),
        _section("good"),
        _section("bad-b", etapa="nowhere"),
    )

    assert [p["rule_id"] for p in problems] == ["bad-a", "bad-b"]
    assert "'bad-a'" in problems[0]["message"]
    assert "'bad-b'" in problems[1]["message"]
    assert all(p["message"] in out["message"] for p in problems)


def test_validate_reports_a_repeated_section_alongside_another_invalid_one(tmp_path, capsys):
    _, problems = _catalog_problems(
        tmp_path,
        capsys,
        _section("dup"),
        _section("bad", etapa="nowhere"),
        _section("dup"),
    )

    assert [p["rule_id"] for p in problems] == ["bad", "dup"]
    assert "more than once" in problems[1]["message"]


def test_validate_reports_a_header_without_an_id_and_keeps_checking(tmp_path, capsys):
    _, problems = _catalog_problems(
        tmp_path,
        capsys,
        "## (v1)\n\n- fuerza: alerta\n\n",
        _section("bad", etapa="nowhere"),
    )

    assert len(problems) == 2
    assert "has no id" in problems[0]["message"]
    assert problems[1]["rule_id"] == "bad"


def test_validate_reports_only_the_first_problem_of_a_section(tmp_path, capsys):
    _, problems = _catalog_problems(
        tmp_path, capsys, _section("bad", fuerza="muy-fuerte", etapa="nowhere")
    )

    assert [p["rule_id"] for p in problems] == ["bad"]


def test_validate_keeps_the_single_catalog_problem_message_and_rule_id(tmp_path, capsys):
    _, problems = _catalog_problems(
        tmp_path, capsys, _section("good"), _section("bad", fuerza="muy-fuerte")
    )

    (problem,) = problems
    assert problem["rule_id"] == "bad"
    assert problem["message"].startswith("golden rule 'bad'")


def test_validate_lists_catalog_problems_with_binding_and_skill_problems(tmp_path, capsys):
    config_dir, skills_dir = _project(tmp_path, skills=[])
    (config_dir / "mllc-golden-rules.md").write_text(
        _section("bad-a", fuerza="x") + _section("bad-b", etapa="x"), encoding="utf-8"
    )

    code, out = _run(capsys, ["config", "validate", *_flags(config_dir, skills_dir)])

    assert code == 1
    areas = [p["area"] for p in out["details"]["problems"]]
    assert areas.count("catalog") == 2 and "skills" in areas


def test_validate_returns_the_rule_count_for_a_valid_catalog(tmp_path, capsys):
    config_dir, skills_dir = _project(tmp_path)
    (config_dir / "mllc-golden-rules.md").write_text(
        _section("one") + _section("two"), encoding="utf-8"
    )

    code, out = _run(capsys, ["config", "validate", *_flags(config_dir, skills_dir)])

    assert code == 0, out
    assert out["valid"] is True and out["rules"] == 2


def test_validate_fails_on_a_binding_that_is_not_valid_json(tmp_path, capsys):
    config_dir, skills_dir = _project(tmp_path)
    (config_dir / "mllc-bindings.json").write_text("{not json", encoding="utf-8")

    code, out = _run(capsys, ["config", "validate", *_flags(config_dir, skills_dir)])

    assert code == 1
    assert out["details"]["problems"][0]["area"] == "binding"


def test_validate_fails_on_a_binding_entry_of_the_wrong_shape(tmp_path, capsys):
    bindings = {**DEFAULT_BINDINGS, "model": {
        "capabilities": "run-experiments", "nuclear": "ml-modeling-lab", "support": []}}
    config_dir, skills_dir = _project(tmp_path, bindings)

    code, out = _run(capsys, ["config", "validate", *_flags(config_dir, skills_dir)])

    assert code == 1
    assert "model" in out["message"]


def test_validate_fails_on_a_stage_the_pipeline_does_not_have(tmp_path, capsys):
    bindings = {**DEFAULT_BINDINGS, "serving": {
        "capabilities": [], "nuclear": "frame-initiative", "support": []}}
    config_dir, skills_dir = _project(tmp_path, bindings)

    code, out = _run(capsys, ["config", "validate", *_flags(config_dir, skills_dir)])

    assert code == 1
    assert "serving" in out["message"]


def test_validate_reports_every_shape_problem_in_one_pass(tmp_path, capsys):
    bindings = {
        **DEFAULT_BINDINGS,
        "model": {"capabilities": [], "support": []},
        "dataset": {**DEFAULT_BINDINGS["dataset"], "support": "notebook-report"},
        "serving": {"capabilities": [], "nuclear": "frame-initiative", "support": []},
    }
    config_dir, skills_dir = _project(
        tmp_path,
        bindings,
        skills=_bound_skills(DEFAULT_BINDINGS) - {"training-universe-builder"},
    )

    code, out = _run(capsys, ["config", "validate", *_flags(config_dir, skills_dir)])

    assert code == 1
    found = {(p["area"], p.get("stage")) for p in out["details"]["problems"]}
    assert {("binding", "model"), ("binding", "dataset"), ("binding", "serving")} <= found
    assert ("skills", "observe") in found


def test_validate_without_a_skills_dir_checks_shape_and_says_skills_were_not_checked(
    tmp_path, capsys
):
    config_dir, _ = _project(tmp_path, skills=[])

    code, out = _run(capsys, ["config", "validate", *_flags(config_dir)])

    assert code == 0, out
    assert out["skills_checked"] is False


# --- config set-binding ------------------------------------------------------


def test_set_binding_changes_one_stage_and_keeps_the_rest(tmp_path, capsys):
    config_dir, skills_dir = _project(tmp_path)
    _skill(skills_dir, "my-lab")

    code, out = _run(
        capsys,
        ["config", "set-binding", *_flags(config_dir, skills_dir),
         "--stage", "model", "--nuclear", "my-lab"],
    )

    assert code == 0, out
    assert out["stage"] == "model"
    assert out["binding"]["nuclear"] == "my-lab"
    assert out["previous"]["nuclear"] == "ml-modeling-lab"
    written = json.loads((config_dir / "mllc-bindings.json").read_text(encoding="utf-8"))
    assert written["bindings"]["model"]["nuclear"] == "my-lab"
    assert written["bindings"]["model"]["capabilities"] == DEFAULT_BINDINGS["model"]["capabilities"]
    assert written["bindings"]["intake"] == DEFAULT_BINDINGS["intake"]
    _, shown = _run(capsys, ["config", "show", *_flags(config_dir, skills_dir)])
    assert shown["binding"]["stages"]["model"]["nuclear"] == "my-lab"


def test_set_binding_replaces_support_and_capabilities_when_given(tmp_path, capsys):
    config_dir, skills_dir = _project(tmp_path)
    _skill(skills_dir, "helper")

    code, out = _run(
        capsys,
        ["config", "set-binding", *_flags(config_dir, skills_dir),
         "--stage", "model", "--nuclear", "ml-modeling-lab",
         "--support", '["helper"]', "--capabilities", '["run-experiments"]'],
    )

    assert code == 0, out
    assert out["binding"]["support"] == ["helper"]
    assert out["binding"]["capabilities"] == ["run-experiments"]


def test_set_binding_rejects_a_missing_skill_and_writes_nothing(tmp_path, capsys):
    config_dir, skills_dir = _project(tmp_path)
    before = (config_dir / "mllc-bindings.json").read_text(encoding="utf-8")

    code, out = _run(
        capsys,
        ["config", "set-binding", *_flags(config_dir, skills_dir),
         "--stage", "model", "--nuclear", "ghost-skill"],
    )

    assert code == 1
    assert out["error"] == "validation_error"
    assert "model" in out["message"] and "ghost-skill" in out["message"]
    assert (config_dir / "mllc-bindings.json").read_text(encoding="utf-8") == before


def test_set_binding_rejects_a_missing_support_skill_and_writes_nothing(tmp_path, capsys):
    config_dir, skills_dir = _project(tmp_path)
    before = (config_dir / "mllc-bindings.json").read_text(encoding="utf-8")

    code, out = _run(
        capsys,
        ["config", "set-binding", *_flags(config_dir, skills_dir),
         "--stage", "model", "--nuclear", "ml-modeling-lab", "--support", '["ghost"]'],
    )

    assert code == 1
    assert "ghost" in out["message"]
    assert (config_dir / "mllc-bindings.json").read_text(encoding="utf-8") == before


def test_set_binding_rejects_an_unknown_stage(tmp_path, capsys):
    config_dir, skills_dir = _project(tmp_path)

    code, out = _run(
        capsys,
        ["config", "set-binding", *_flags(config_dir, skills_dir),
         "--stage", "serving", "--nuclear", "frame-initiative"],
    )

    assert code == 1
    assert "serving" in out["message"]


def test_set_binding_needs_the_skills_dir_to_verify_the_skill(tmp_path, capsys):
    config_dir, _ = _project(tmp_path)
    before = (config_dir / "mllc-bindings.json").read_text(encoding="utf-8")

    code, out = _run(
        capsys,
        ["config", "set-binding", *_flags(config_dir),
         "--stage", "model", "--nuclear", "ml-modeling-lab"],
    )

    assert code == 1
    assert "skills" in out["message"]
    assert (config_dir / "mllc-bindings.json").read_text(encoding="utf-8") == before


def test_set_binding_without_a_binding_file_seeds_one_from_the_reference(tmp_path, capsys):
    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    skills_dir = tmp_path / "skills"
    for name in _bound_skills(DEFAULT_BINDINGS) | {"my-lab"}:
        _skill(skills_dir, name)

    code, out = _run(
        capsys,
        ["config", "set-binding", *_flags(config_dir, skills_dir),
         "--stage", "model", "--nuclear", "my-lab"],
    )

    assert code == 0, out
    written = json.loads((config_dir / "mllc-bindings.json").read_text(encoding="utf-8"))
    assert set(written["bindings"]) == set(DEFAULT_BINDINGS)
    assert written["bindings"]["model"]["nuclear"] == "my-lab"


def test_set_binding_can_bind_a_stage_the_file_does_not_list(tmp_path, capsys):
    bindings = {k: v for k, v in DEFAULT_BINDINGS.items() if k != "deploy"}
    config_dir, skills_dir = _project(tmp_path, bindings)

    code, out = _run(
        capsys,
        ["config", "set-binding", *_flags(config_dir, skills_dir),
         "--stage", "deploy", "--nuclear", "frame-initiative", "--support", "[]"],
    )

    assert code == 0, out
    assert out["previous"] is None
    assert out["binding"]["nuclear"] == "frame-initiative"


def test_set_binding_leaves_the_journal_alone(tmp_path, capsys):
    root = str(tmp_path / ".mllc")
    _run(capsys, ["--root", root, "initialize"])
    config_dir, skills_dir = _project(tmp_path)
    _skill(skills_dir, "my-lab")
    before = {
        p: p.read_bytes() for p in (tmp_path / ".mllc").rglob("*") if p.is_file()
    }

    code, _ = _run(
        capsys,
        ["--root", root, "config", "set-binding", *_flags(config_dir, skills_dir),
         "--stage", "model", "--nuclear", "my-lab"],
    )
    _run(capsys, ["--root", root, "config", "show", *_flags(config_dir, skills_dir)])
    _run(capsys, ["--root", root, "config", "validate", *_flags(config_dir, skills_dir)])

    assert code == 0
    after = {p: p.read_bytes() for p in (tmp_path / ".mllc").rglob("*") if p.is_file()}
    assert after == before


def test_config_commands_work_without_an_initiative(tmp_path, capsys):
    config_dir, skills_dir = _project(tmp_path)

    code, out = _run(
        capsys, ["--root", str(tmp_path / ".mllc"), "config", "validate", *_flags(config_dir, skills_dir)]
    )

    assert code == 0, out
    assert _journal_files(tmp_path) == []
