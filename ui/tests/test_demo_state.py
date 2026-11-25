"""The demo project exposes, through the real core's ``inspect()``, every
state the tracking panel has to show."""

from __future__ import annotations

from pathlib import Path

import pytest

from mllc_core.operations import Core
from mllc_core.schema import ENTRY_RULE_EVALUATION_RECORDED
from mllc_ui.demo import build_demo_project


@pytest.fixture
def demo_root(tmp_path: Path) -> Path:
    return build_demo_project(tmp_path / "demo")


def _view(root: Path):
    return Core(root / ".mllc").inspect()


def _only(view, stage: str, *, selection: str | None = None):
    results = [
        r
        for r in view.results_by_stage[stage]
        if selection is None or r.selection == selection
    ]
    assert len(results) == 1, (stage, selection, [r.selection for r in results])
    return results[0]


def test_project_root_is_the_directory_holding_mllc(demo_root: Path, tmp_path: Path) -> None:
    assert demo_root == tmp_path / "demo"
    assert (demo_root / ".mllc").is_dir()
    assert _view(demo_root).initiative_id


def test_early_stages_are_current_and_the_path_stops_at_features(demo_root: Path) -> None:
    view = _view(demo_root)
    for stage in ("intake", "understand", "observe"):
        result = _only(view, stage)
        assert (result.selection, result.validity) == ("vigente", "valido")
    assert [r.stage for s in view.results_by_stage.values() for r in s if r.result_id in view.current_path] == [
        "intake",
        "understand",
        "observe",
    ]
    assert view.next_recommended_stage == "features"


def test_decisions_come_with_and_without_rationale(demo_root: Path) -> None:
    view = _view(demo_root)
    with_rationale = _only(view, "intake").decisions[0]
    assert with_rationale["decision"] == "aceptar"
    assert with_rationale["rationale"]
    assert _only(view, "understand").decisions[0]["rationale"] is None
    observe = _only(view, "observe").decisions[0]
    assert observe["decision"] == "aceptar-condicionalmente"
    assert observe["rationale"]
    for result in (r for s in view.results_by_stage.values() for r in s):
        assert all(d["decided_by"] == "data_scientist" for d in result.decisions)


def test_features_result_is_blocked_by_a_failed_blocking_rule(demo_root: Path) -> None:
    view = _view(demo_root)
    features = _only(view, "features")
    assert (features.selection, features.validity) == ("aceptado", "requiere_revision")
    blocking = [
        e
        for e in _all_evaluations(demo_root)
        if e["result_id"] == features.result_id and e["effective_force"] == "bloqueante"
    ]
    assert [(e["rule_id"], e["outcome"]) for e in blocking] == [
        ("features-as-of-sin-leakage", "no_cumple")
    ]
    assert blocking[0]["evidence"]
    assert features.result_id in view.blockers


def test_a_non_blocking_evaluation_is_also_present(demo_root: Path) -> None:
    forces = {e["effective_force"] for e in _all_evaluations(demo_root)}
    assert forces == {"bloqueante", "alerta"}


def test_substitution_supersedes_dataset_and_flags_the_model_for_review(demo_root: Path) -> None:
    view = _view(demo_root)
    old, new = view.results_by_stage["dataset"]
    assert (old.selection, old.validity) == ("sustituido", "valido")
    assert (new.selection, new.validity) == ("vigente", "valido")
    assert new.decisions[0]["rationale"]
    model = _only(view, "model")
    assert (model.selection, model.validity) == ("aceptado", "requiere_revision")
    assert old.result_id in model.depends_on
    assert model.result_id in view.blockers


def test_deploy_is_accepted_but_not_attested(demo_root: Path) -> None:
    view = _view(demo_root)
    deploy = _only(view, "deploy")
    assert (deploy.selection, deploy.validity) == ("aceptado", "valido")
    assert [d["decision"] for d in deploy.decisions] == ["aceptar"]
    assert view.blockers == tuple(
        r.result_id for r in (_only(view, "features"), _only(view, "model"))
    )


def _all_evaluations(root: Path) -> list[dict]:
    return [
        e.payload
        for e in Core(root / ".mllc").journal.read_all()
        if e.kind == ENTRY_RULE_EVALUATION_RECORDED
    ]


# ---------------------------------------------------------------------------
# Stage artifacts
# ---------------------------------------------------------------------------
def _ref_path(ref) -> str:
    return ref["location"]


def _referenced(root: Path) -> set[str]:
    view = _view(root)
    return {
        _ref_path(ref)
        for results in view.results_by_stage.values()
        for r in results
        for ref in r.artifact_refs
    }


def _on_disk(root: Path) -> set[str]:
    return {
        p.relative_to(root).as_posix()
        for p in (root / "mllc-artifacts").rglob("*")
        if p.is_file()
    }


def test_artifacts_live_under_a_directory_per_stage(demo_root: Path) -> None:
    stages = {"intake", "understand", "observe", "features", "dataset", "model", "deploy"}
    on_disk = _on_disk(demo_root)
    assert on_disk
    for rel in on_disk:
        parts = rel.split("/")
        assert parts[0] == "mllc-artifacts" and parts[1] in stages and len(parts) >= 3


def test_markdown_png_and_notebook_artifacts_exist(demo_root: Path) -> None:
    suffixes = {Path(rel).suffix for rel in _on_disk(demo_root)}
    assert {".md", ".png", ".ipynb"} <= suffixes


def test_some_artifacts_are_referenced_and_some_are_not(demo_root: Path) -> None:
    on_disk = _on_disk(demo_root)
    referenced = _referenced(demo_root)
    assert on_disk & referenced
    assert on_disk - referenced


def test_exactly_one_reference_points_to_a_missing_file(demo_root: Path) -> None:
    missing = [rel for rel in _referenced(demo_root) if not (demo_root / rel).is_file()]
    assert len(missing) == 1
    assert missing[0].startswith("mllc-artifacts/")


def test_references_are_both_described_and_automatically_registered(demo_root: Path) -> None:
    refs = [
        ref
        for results in _view(demo_root).results_by_stage.values()
        for r in results
        for ref in r.artifact_refs
    ]
    assert all(isinstance(ref.get("skill"), str) and ref["skill"] for ref in refs)
    assert any(ref["auto"] is False and ref["description"] for ref in refs)
    assert any(ref["auto"] is True and ref["description"] is None for ref in refs)
    assert any(ref.get("role") for ref in refs)


def test_references_stay_inside_the_project_root(demo_root: Path) -> None:
    for rel in _referenced(demo_root):
        assert not Path(rel).is_absolute() and ".." not in Path(rel).parts


def test_the_png_is_a_valid_image(demo_root: Path) -> None:
    import struct
    import zlib

    pngs = [p for p in (demo_root / "mllc-artifacts").rglob("*.png")]
    assert pngs
    for png in pngs:
        data = png.read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        pos, chunks = 8, {}
        while pos < len(data):
            (length,) = struct.unpack(">I", data[pos : pos + 4])
            kind = data[pos + 4 : pos + 8]
            body = data[pos + 8 : pos + 8 + length]
            (crc,) = struct.unpack(">I", data[pos + 8 + length : pos + 12 + length])
            assert crc == zlib.crc32(kind + body)
            chunks.setdefault(kind, []).append(body)
            pos += 12 + length
        width, height = struct.unpack(">II", chunks[b"IHDR"][0][:8])
        raw = zlib.decompress(b"".join(chunks[b"IDAT"]))
        assert len(raw) == height * (1 + 3 * width)
        assert b"IEND" in chunks


def test_the_notebook_is_valid_json_with_cells(demo_root: Path) -> None:
    import json

    notebooks = list((demo_root / "mllc-artifacts").rglob("*.ipynb"))
    assert notebooks
    for nb in notebooks:
        doc = json.loads(nb.read_text(encoding="utf-8"))
        assert doc["nbformat"] == 4 and doc["cells"]
