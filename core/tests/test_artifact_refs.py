"""Recording a stage's outputs as artifact references, through the CLI.

Every output of a stage is registered so it is known where the information
is and where it came from. A reference names its ``location``, a readable
``description`` and the ``skill`` that produced it, plus an optional
free-text ``role``. Files under the stage's artifact directory that the
agent did not reference are registered on its behalf, without a
description and attributed to the stage's nuclear skill; ``scratch/`` is
left out. The result header keeps the effective binding the core resolved.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mllc_core.cli import main


def _run(capsys, argv):
    exit_code = main(argv)
    captured = capsys.readouterr()
    return exit_code, json.loads(captured.out)


def _project(tmp_path: Path, capsys) -> tuple[Path, str]:
    root = tmp_path / ".mllc"
    _run(capsys, ["--root", str(root), "initialize"])
    return tmp_path, str(root)


def _last_seq(capsys, root: str) -> int:
    _, view = _run(capsys, ["--root", root, "inspect"])
    return view["last_seq"]


def _record(capsys, root: str, refs, *extra: str, stage: str = "intake"):
    return _run(
        capsys,
        [
            "--root", root, "record-result",
            "--stage", stage,
            "--content", json.dumps({"conclusion": "Alcance acordado."}),
            "--artifact-refs", json.dumps(refs),
            "--expected-last-seq", str(_last_seq(capsys, root)),
            *extra,
        ],
    )


def _intake_result(capsys, root: str) -> dict:
    _, view = _run(capsys, ["--root", root, "inspect"])
    (result,) = view["results_by_stage"]["intake"]
    return result


def _journal_header(root: str) -> dict:
    entries = sorted((Path(root) / "journal").glob("*-result_recorded.json"))
    return json.loads(entries[-1].read_text(encoding="utf-8"))["payload"]["header"]


def _write(project: Path, rel: str, text: str = "x") -> None:
    target = project / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


BRIEF = {
    "location": "mllc-artifacts/intake/brief.md",
    "description": "Brief del proyecto acordado con el área comercial",
    "skill": "frame-initiative",
    "role": "brief",
}


def test_a_reference_with_location_description_skill_and_role_is_recorded(tmp_path, capsys):
    project, root = _project(tmp_path, capsys)
    _write(project, "mllc-artifacts/intake/brief.md")

    code, out = _record(capsys, root, [BRIEF])

    assert code == 0, out
    assert _intake_result(capsys, root)["artifact_refs"] == [
        {
            "location": "mllc-artifacts/intake/brief.md",
            "description": "Brief del proyecto acordado con el área comercial",
            "skill": "frame-initiative",
            "role": "brief",
            "auto": False,
        }
    ]


def test_role_is_optional_and_a_location_need_not_be_a_local_file(tmp_path, capsys):
    _, root = _project(tmp_path, capsys)
    ref = {
        "location": "s3://bucket/exports/universo.parquet",
        "description": "Export del universo",
        "skill": "frame-initiative",
    }

    code, out = _record(capsys, root, [ref])

    assert code == 0, out
    assert _intake_result(capsys, root)["artifact_refs"] == [{**ref, "auto": False}]


@pytest.mark.parametrize(
    "ref",
    [
        {"description": "d", "skill": "s"},
        {"location": "a.md", "skill": "s"},
        {"location": "a.md", "description": "d"},
        {"location": "", "description": "d", "skill": "s"},
        {"location": "a.md", "description": "   ", "skill": "s"},
        {"location": "a.md", "description": "d", "skill": 7},
        {"location": "a.md", "description": "d", "skill": "s", "role": 3},
        {"location": "a.md", "description": "d", "skill": "s", "auto": True},
        {"path": "a.md", "label": "legacy"},
        "mllc-artifacts/intake/brief.md",
        42,
    ],
)
def test_a_malformed_reference_is_rejected_without_writing_anything(tmp_path, capsys, ref):
    _, root = _project(tmp_path, capsys)
    before = _last_seq(capsys, root)

    code, out = _record(capsys, root, [BRIEF, ref])

    assert code == 1
    assert out["error"] == "validation_error"
    assert _last_seq(capsys, root) == before


def test_artifact_refs_must_be_a_list(tmp_path, capsys):
    _, root = _project(tmp_path, capsys)
    before = _last_seq(capsys, root)

    code, out = _record(capsys, root, BRIEF)

    assert code == 1 and out["error"] == "validation_error"
    assert _last_seq(capsys, root) == before


def test_an_unreferenced_file_under_the_stage_dir_is_registered_for_the_nuclear_skill(
    tmp_path, capsys
):
    project, root = _project(tmp_path, capsys)
    _write(project, "mllc-artifacts/intake/brief.md")
    _write(project, "mllc-artifacts/intake/notas/entrevista.md")
    _write(project, "mllc-artifacts/understand/otra-etapa.md")

    code, out = _record(capsys, root, [BRIEF])

    assert code == 0, out
    assert _intake_result(capsys, root)["artifact_refs"] == [
        {**BRIEF, "auto": False},
        {
            "location": "mllc-artifacts/intake/notas/entrevista.md",
            "description": None,
            "skill": "frame-initiative",
            "auto": True,
        },
    ]


def test_a_reference_written_with_a_leading_dot_slash_still_counts_as_referenced(
    tmp_path, capsys
):
    project, root = _project(tmp_path, capsys)
    _write(project, "mllc-artifacts/intake/brief.md")

    code, out = _record(capsys, root, [{**BRIEF, "location": "./mllc-artifacts/intake/brief.md"}])

    assert code == 0, out
    refs = _intake_result(capsys, root)["artifact_refs"]
    assert [r["auto"] for r in refs] == [False]


def test_a_file_an_earlier_result_of_the_stage_already_references_is_not_registered_again(
    tmp_path, capsys
):
    project, root = _project(tmp_path, capsys)
    _write(project, "mllc-artifacts/intake/brief.md")
    _record(capsys, root, [BRIEF])
    _write(project, "mllc-artifacts/intake/brief_v2.md")

    code, out = _record(capsys, root, [])

    assert code == 0, out
    _, view = _run(capsys, ["--root", root, "inspect"])
    first, second = view["results_by_stage"]["intake"]
    assert [r["location"] for r in first["artifact_refs"]] == ["mllc-artifacts/intake/brief.md"]
    assert second["artifact_refs"] == [
        {
            "location": "mllc-artifacts/intake/brief_v2.md",
            "description": None,
            "skill": "frame-initiative",
            "auto": True,
        }
    ]


def test_files_under_scratch_and_hidden_files_are_not_registered(tmp_path, capsys):
    project, root = _project(tmp_path, capsys)
    _write(project, "mllc-artifacts/intake/scratch/borrador.sql")
    _write(project, "mllc-artifacts/intake/scratch/sub/tmp.csv")
    _write(project, "mllc-artifacts/intake/.ipynb_checkpoints/nb.ipynb")
    _write(project, "mllc-artifacts/intake/.DS_Store")

    code, out = _record(capsys, root, [])

    assert code == 0, out
    assert _intake_result(capsys, root)["artifact_refs"] == []


def test_auto_registration_follows_the_artifact_root_the_harness_passes(tmp_path, capsys):
    project, root = _project(tmp_path, capsys)
    _write(project, "mllc-artifacts/intake/default-root.md")
    _write(project, "otros-artefactos/intake/reporte.md")

    code, out = _record(capsys, root, [], "--artifact-root", "otros-artefactos")

    assert code == 0, out
    assert [r["location"] for r in _intake_result(capsys, root)["artifact_refs"]] == [
        "otros-artefactos/intake/reporte.md"
    ]


def test_auto_registered_files_take_the_nuclear_of_the_project_binding(tmp_path, capsys):
    project, root = _project(tmp_path, capsys)
    config_dir = project / ".harness"
    config_dir.mkdir()
    (config_dir / "mllc-bindings.json").write_text(
        json.dumps(
            {"bindings": {"intake": {"nuclear": "mi-encuadre", "support": ["apoyo"]}}}
        ),
        encoding="utf-8",
    )
    _write(project, "mllc-artifacts/intake/brief.md")

    code, out = _record(capsys, root, [], "--config-dir", str(config_dir))

    assert code == 0, out
    (ref,) = _intake_result(capsys, root)["artifact_refs"]
    assert ref["skill"] == "mi-encuadre" and ref["auto"] is True


def test_the_result_header_keeps_the_effective_binding(tmp_path, capsys):
    _, root = _project(tmp_path, capsys)

    code, out = _record(capsys, root, [], stage="intake")

    assert code == 0, out
    expected = {
        "stage": "intake",
        "capabilities": ["frame-initiative"],
        "nuclear": "frame-initiative",
        "support": [],
    }
    assert _journal_header(root)["binding"] == expected
    assert _intake_result(capsys, root)["binding"] == expected


def test_the_header_binding_carries_the_support_skills_of_the_project_binding(
    tmp_path, capsys
):
    project, root = _project(tmp_path, capsys)
    config_dir = project / ".harness"
    config_dir.mkdir()
    (config_dir / "mllc-bindings.json").write_text(
        json.dumps(
            {
                "bindings": {
                    "intake": {
                        "capabilities": ["frame-initiative"],
                        "nuclear": "mi-encuadre",
                        "support": ["apoyo-a", "apoyo-b"],
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    code, out = _record(capsys, root, [], "--config-dir", str(config_dir))

    assert code == 0, out
    header = _journal_header(root)
    assert header["binding"]["nuclear"] == "mi-encuadre"
    assert header["binding"]["support"] == ["apoyo-a", "apoyo-b"]


def test_a_stage_the_binding_does_not_bind_is_rejected_without_writing(tmp_path, capsys):
    project, root = _project(tmp_path, capsys)
    config_dir = project / ".harness"
    config_dir.mkdir()
    (config_dir / "mllc-bindings.json").write_text(
        json.dumps({"bindings": {"understand": {"nuclear": "x"}}}), encoding="utf-8"
    )
    before = _last_seq(capsys, root)

    code, out = _record(capsys, root, [], "--config-dir", str(config_dir))

    assert code == 1 and out["error"] == "validation_error"
    assert _last_seq(capsys, root) == before
