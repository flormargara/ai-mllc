from mllc_core.operations import Core
from mllc_core.schema import JOURNAL_SCHEMA_VERSION


def test_every_entry_stamps_schema_version(core: Core) -> None:
    core.initialize()
    seq = core.journal.last_seq()
    core.record_result(stage="intake", content={"conclusion": "fixture"}, expected_last_seq=seq)

    for entry in core.journal.read_all():
        assert entry.schema_version == JOURNAL_SCHEMA_VERSION


def test_migrate_seam_is_present_and_does_not_mutate(core: Core) -> None:
    core.initialize()
    seq_before = core.journal.last_seq()
    result = core.migrate()
    assert result["migrated"] is False
    assert result["current_schema_version"] == JOURNAL_SCHEMA_VERSION
    assert core.journal.last_seq() == seq_before


# -- reading a journal written with the previous schema ------------------

import json  # noqa: E402
from pathlib import Path  # noqa: E402

from mllc_core.cli import main  # noqa: E402


def _write_entry(journal_dir: Path, seq: int, kind: str, payload: dict) -> None:
    journal_dir.mkdir(parents=True, exist_ok=True)
    entry = {
        "seq": seq,
        "kind": kind,
        "recorded_at": "2026-01-01T00:00:00+00:00",
        "schema_version": 1,
        "payload": payload,
    }
    (journal_dir / f"{seq:06d}-{kind}.json").write_text(json.dumps(entry), encoding="utf-8")


def _legacy_journal(root: Path) -> None:
    journal = root / "journal"
    _write_entry(journal, 1, "initiative_created", {"initiative_id": "initiative_legacy0001"})
    _write_entry(
        journal,
        2,
        "result_recorded",
        {
            "header": {
                "result_id": "result_legacy00001",
                "initiative_id": "initiative_legacy0001",
                "stage": "intake",
                "schema_version": 1,
                "depends_on": [],
                "artifact_refs": [
                    "mllc-artifacts/intake/brief.md",
                    {"path": "mllc-artifacts/intake/fuentes.md", "label": "Fuentes"},
                    {"path": "mllc-artifacts/intake/sin-etiqueta.md"},
                    42,
                ],
                "rule_evaluations": [],
            },
            "content": {"conclusion": "Alcance acordado."},
        },
    )
    _write_entry(
        journal,
        3,
        "decision_recorded",
        {
            "result_id": "result_legacy00001",
            "decision": "aceptar",
            "decided_by": "ds",
            "rationale": None,
        },
    )


def test_a_journal_written_with_the_previous_schema_is_read_by_inspect(tmp_path, capsys):
    root = tmp_path / ".mllc"
    _legacy_journal(root)

    code = main(["--root", str(root), "inspect"])
    view = json.loads(capsys.readouterr().out)

    assert code == 0, view
    (result,) = view["results_by_stage"]["intake"]
    assert result["selection"] == "vigente"
    assert result["binding"] is None
    assert result["artifact_refs"] == [
        {"location": "mllc-artifacts/intake/brief.md", "description": None, "skill": None, "auto": False},
        {"location": "mllc-artifacts/intake/fuentes.md", "description": "Fuentes", "skill": None, "auto": False},
        {"location": "mllc-artifacts/intake/sin-etiqueta.md", "description": None, "skill": None, "auto": False},
        42,
    ]


def test_a_new_result_can_follow_a_previous_schema_journal(tmp_path, capsys):
    root = tmp_path / ".mllc"
    _legacy_journal(root)

    code = main(
        [
            "--root", str(root), "record-result", "--stage", "understand",
            "--content", "{}", "--depends-on", '["result_legacy00001"]',
            "--expected-last-seq", "3",
        ]
    )
    out = json.loads(capsys.readouterr().out)

    assert code == 0, out
    main(["--root", str(root), "inspect"])
    view = json.loads(capsys.readouterr().out)
    assert len(view["results_by_stage"]["understand"]) == 1
    assert view["results_by_stage"]["intake"][0]["selection"] == "vigente"


def test_the_schema_version_is_bumped_for_the_new_reference_shape() -> None:
    assert JOURNAL_SCHEMA_VERSION == 2
