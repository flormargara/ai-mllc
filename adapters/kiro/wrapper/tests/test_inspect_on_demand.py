"""`mllc-kiro inspect --stage` / `--result-id`: asking MLLC for one result.

The wrapper forwards the target to the core and reshapes the reply: a
known stage or result comes back complete, an unknown one is a
``recoverable`` envelope, never success.
"""

from __future__ import annotations

import json
from pathlib import Path

from mllc_kiro.adapter import STATUS_OK, STATUS_RECOVERABLE
from mllc_kiro.cli import main


def _run(capsys, root: Path, *argv: str) -> dict:
    code = main(["--root", str(root), *argv])
    out = json.loads(capsys.readouterr().out)
    assert code == 0, out
    return out


def _close_intake(capsys, root: Path, refs: list[dict]) -> str:
    seq = _run(capsys, root, "inspect")["data"]["last_seq"]
    rec = _run(
        capsys, root,
        "record-result",
        "--stage", "intake",
        "--content", json.dumps({"conclusion": "brief", "_payload": "opaque detail"}),
        "--artifact-refs", json.dumps(refs),
        "--expected-last-seq", str(seq),
    )
    result_id = rec["data"]["result_id"]
    seq = _run(capsys, root, "inspect")["data"]["last_seq"]
    _run(
        capsys, root,
        "decide",
        "--result-id", result_id,
        "--decision", "aceptar",
        "--decided-by", "data_scientist",
        "--expected-last-seq", str(seq),
    )
    return result_id


def test_inspect_stage_and_result_id_return_the_result_complete(root, capsys):
    _run(capsys, root, "initialize")
    refs = [{"location": "mllc-artifacts/intake/brief.md", "description": "brief", "skill": "s"}]
    result_id = _close_intake(capsys, root, refs)

    by_stage = _run(capsys, root, "inspect", "--stage", "intake")
    by_id = _run(capsys, root, "inspect", "--result-id", result_id)

    for env in (by_stage, by_id):
        assert env["status"] == STATUS_OK
        assert env["data"]["result_id"] == result_id
        # As the core stores them: declared refs are stamped not automatic.
        assert env["data"]["artifact_refs"] == [{**ref, "auto": False} for ref in refs]
        assert env["data"]["content"]["_payload"] == "opaque detail"


def test_inspect_unknown_target_is_recoverable(root, capsys):
    _run(capsys, root, "initialize")

    missing_stage = _run(capsys, root, "inspect", "--stage", "intake")
    missing_id = _run(capsys, root, "inspect", "--result-id", "result_nope")
    bad_stage = _run(capsys, root, "inspect", "--stage", "nope")

    assert missing_stage["status"] == STATUS_RECOVERABLE
    assert missing_stage["kind"] == "not_found"
    assert missing_id["status"] == STATUS_RECOVERABLE
    assert missing_id["kind"] == "not_found"
    assert bad_stage["status"] == STATUS_RECOVERABLE
    assert bad_stage["kind"] == "validation_error"


def test_the_protocol_explains_asking_for_more_context_with_inspect() -> None:
    protocol = (
        Path(__file__).resolve().parents[2] / "skills" / "mllc-operations" / "SKILL.md"
    ).read_text(encoding="utf-8")
    assert "mllc-kiro inspect --stage <stage>" in protocol
    assert "mllc-kiro inspect --result-id <id>" in protocol
