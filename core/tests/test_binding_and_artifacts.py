"""Binding and artifact location in the engineered context, through the CLI.

A stage contract declares capabilities, never a skill; the binding
configuration says which skill carries a stage's work. ``compose-context``
resolves that binding and the stage's artifact location from paths the
harness adapter passes in — the configuration directory and the artifact
root — so every harness gets the same answer without the core knowing any
harness layout.
"""

from __future__ import annotations

import json
from pathlib import Path

from mllc_core.cli import main

_STAGES = ("intake", "understand", "observe", "features", "dataset", "model", "deploy")


def _run(capsys, argv):
    exit_code = main(argv)
    captured = capsys.readouterr()
    return exit_code, json.loads(captured.out)


def _initialized_root(tmp_path: Path, capsys) -> str:
    root = str(tmp_path / ".mllc")
    _run(capsys, ["--root", root, "initialize"])
    return root


def _write_bindings(config_dir: Path, bindings: dict) -> Path:
    config_dir.mkdir(parents=True, exist_ok=True)
    path = config_dir / "mllc-bindings.json"
    path.write_text(json.dumps({"bindings": bindings}), encoding="utf-8")
    return path


def test_without_a_config_dir_every_stage_resolves_to_the_reference_nuclear_binding(
    tmp_path, capsys
):
    root = _initialized_root(tmp_path, capsys)
    for stage in _STAGES:
        code, out = _run(capsys, ["--root", root, "compose-context", "--stage", stage])
        assert code == 0, out
        binding = out["binding"]
        assert binding["stage"] == stage
        assert binding["nuclear"], f"stage {stage} must bind a nuclear skill"
        assert isinstance(binding["support"], list)


def test_the_reference_bindings_name_the_reference_skills(tmp_path, capsys):
    # Known-good literals from the reference project: even the lightest
    # stage runs its work through a bound nuclear skill.
    root = _initialized_root(tmp_path, capsys)
    _, intake = _run(capsys, ["--root", root, "compose-context", "--stage", "intake"])
    assert intake["binding"] == {
        "stage": "intake",
        "capabilities": ["frame-initiative"],
        "nuclear": "frame-initiative",
        "support": [],
    }
    _, model = _run(capsys, ["--root", root, "compose-context", "--stage", "model"])
    assert model["binding"]["nuclear"] == "ml-modeling-lab"


def test_the_reference_bindings_offer_the_notebook_report_where_the_work_is_reported(
    tmp_path, capsys
):
    # Known-good literal from the reference project: the optional report skill
    # supports the four working stages, never understand (its nuclear skill
    # brings its own report).
    root = _initialized_root(tmp_path, capsys)
    for stage in ("observe", "features", "dataset", "model"):
        _, out = _run(capsys, ["--root", root, "compose-context", "--stage", stage])
        assert "notebook-report" in out["binding"]["support"], stage
    for stage in ("intake", "understand", "deploy"):
        _, out = _run(capsys, ["--root", root, "compose-context", "--stage", stage])
        assert "notebook-report" not in out["binding"]["support"], stage


def test_a_project_binding_in_the_config_dir_overrides_the_reference(tmp_path, capsys):
    root = _initialized_root(tmp_path, capsys)
    config_dir = tmp_path / "harness-config"
    _write_bindings(
        config_dir,
        {
            "features": {
                "capabilities": ["harvest-features"],
                "nuclear": "my-custom-feature-skill",
                "support": ["helper"],
            }
        },
    )
    code, out = _run(
        capsys,
        ["--root", root, "compose-context", "--stage", "features",
         "--config-dir", str(config_dir)],
    )
    assert code == 0, out
    assert out["binding"] == {
        "stage": "features",
        "capabilities": ["harvest-features"],
        "nuclear": "my-custom-feature-skill",
        "support": ["helper"],
    }


def test_a_config_dir_without_a_binding_file_falls_back_to_the_reference(
    tmp_path, capsys
):
    root = _initialized_root(tmp_path, capsys)
    config_dir = tmp_path / "empty-config"
    config_dir.mkdir()
    code, out = _run(
        capsys,
        ["--root", root, "compose-context", "--stage", "intake",
         "--config-dir", str(config_dir)],
    )
    assert code == 0, out
    assert out["binding"]["nuclear"] == "frame-initiative"


def test_an_explicit_binding_config_path_wins_over_the_config_dir(tmp_path, capsys):
    root = _initialized_root(tmp_path, capsys)
    config_dir = tmp_path / "harness-config"
    _write_bindings(config_dir, {"intake": {"nuclear": "from-config-dir"}})
    explicit = _write_bindings(tmp_path / "elsewhere", {"intake": {"nuclear": "explicit"}})
    code, out = _run(
        capsys,
        ["--root", root, "compose-context", "--stage", "intake",
         "--config-dir", str(config_dir), "--binding-config-path", str(explicit)],
    )
    assert code == 0, out
    assert out["binding"]["nuclear"] == "explicit"


def test_a_stage_with_no_binding_is_a_recoverable_rejection(tmp_path, capsys):
    root = _initialized_root(tmp_path, capsys)
    config_dir = tmp_path / "harness-config"
    _write_bindings(config_dir, {})
    journal_before = sorted((Path(root) / "journal").iterdir())
    code, out = _run(
        capsys,
        ["--root", root, "compose-context", "--stage", "intake",
         "--config-dir", str(config_dir)],
    )
    assert code == 1
    assert out["error"] == "validation_error"
    assert "intake" in out["message"]
    assert sorted((Path(root) / "journal").iterdir()) == journal_before


def test_a_binding_without_a_nuclear_skill_is_rejected(tmp_path, capsys):
    root = _initialized_root(tmp_path, capsys)
    config_dir = tmp_path / "harness-config"
    _write_bindings(config_dir, {"intake": {"capabilities": ["frame-initiative"]}})
    code, out = _run(
        capsys,
        ["--root", root, "compose-context", "--stage", "intake",
         "--config-dir", str(config_dir)],
    )
    assert code == 1
    assert out["error"] == "validation_error"


def test_a_missing_explicit_binding_config_is_rejected(tmp_path, capsys):
    root = _initialized_root(tmp_path, capsys)
    code, out = _run(
        capsys,
        ["--root", root, "compose-context", "--stage", "intake",
         "--binding-config-path", str(tmp_path / "does-not-exist.json")],
    )
    assert code == 1
    assert out["error"] == "validation_error"


def test_the_artifact_location_defaults_to_a_root_outside_state(tmp_path, capsys):
    root = _initialized_root(tmp_path, capsys)
    code, out = _run(capsys, ["--root", root, "compose-context", "--stage", "understand"])
    assert code == 0, out
    assert out["artifact_location"] == {
        "root": "mllc-artifacts",
        "stage_dir": "mllc-artifacts/understand",
    }
    # Nothing in the composed context points at canonical state.
    blob = json.dumps(out)
    assert ".mllc" not in blob
    assert "journal" not in blob


def test_the_artifact_location_lives_under_the_root_passed_in(tmp_path, capsys):
    root = _initialized_root(tmp_path, capsys)
    code, out = _run(
        capsys,
        ["--root", root, "compose-context", "--stage", "features",
         "--artifact-root", "model_dev/outputs"],
    )
    assert code == 0, out
    assert out["artifact_location"] == {
        "root": "model_dev/outputs",
        "stage_dir": "model_dev/outputs/features",
    }


def test_compose_context_without_an_initiative_is_not_found(tmp_path, capsys):
    code, out = _run(
        capsys,
        ["--root", str(tmp_path / ".mllc"), "compose-context", "--stage", "intake"],
    )
    assert code == 1
    assert out["error"] == "not_found"


def test_the_shipped_binding_configurations_match_the_reference(tmp_path, capsys):
    # What provisioning seeds into a project must agree with what applies
    # when no project file exists. A harness may ship a subset of stages,
    # but never a different binding for a stage it ships.
    root = _initialized_root(tmp_path, capsys)
    adapters = Path(__file__).resolve().parents[2] / "adapters"
    shipped = sorted(adapters.glob("*/bindings.json"))
    assert shipped, f"expected shipped binding configurations under {adapters}"
    for path in shipped:
        bindings = json.loads(path.read_text(encoding="utf-8"))["bindings"]
        for stage in bindings:
            _, from_file = _run(
                capsys,
                ["--root", root, "compose-context", "--stage", stage,
                 "--binding-config-path", str(path)],
            )
            _, reference = _run(
                capsys, ["--root", root, "compose-context", "--stage", stage]
            )
            assert from_file["binding"] == reference["binding"], (path, stage)


def test_the_reference_bindings_offer_feature_selection_to_features_and_model_only(
    tmp_path, capsys
):
    # Known-good literal from the reference project: the selection skill supports
    # the stage that filters without the target and the stage that selects with
    # it, ahead of the optional report skill; no other stage lists it.
    root = _initialized_root(tmp_path, capsys)
    for stage in _STAGES:
        _, out = _run(capsys, ["--root", root, "compose-context", "--stage", stage])
        support = out["binding"]["support"]
        if stage == "features":
            assert support[-2:] == ["feature-selection", "notebook-report"], support
        elif stage == "model":
            assert support == ["feature-selection", "notebook-report"], support
        else:
            assert "feature-selection" not in support, stage
        assert out["binding"]["nuclear"] != "feature-selection"


def test_the_reference_bindings_name_feature_constructor_and_not_jupyter_notebook(tmp_path, capsys):
    root = _initialized_root(tmp_path, capsys)
    named: set[str] = set()
    for stage in _STAGES:
        _, context = _run(capsys, ["--root", root, "compose-context", "--stage", stage])
        binding = context["binding"]
        named.update([binding["nuclear"], *binding["support"]])
        if stage == "features":
            assert "feature-constructor" in binding["support"]
    assert "jupyter-notebook" not in named


def test_the_core_knows_no_harness_layout() -> None:
    source = Path(__file__).resolve().parents[1] / "src" / "mllc_core"
    for module in source.glob("*.py"):
        text = module.read_text(encoding="utf-8")
        for layout in (".kiro/", ".cursor/", ".github/"):
            assert layout not in text, f"{module.name} names {layout}"
