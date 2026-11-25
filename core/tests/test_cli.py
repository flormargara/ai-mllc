import json

from mllc_core.cli import main


def _run(capsys, argv):
    exit_code = main(argv)
    captured = capsys.readouterr()
    return exit_code, json.loads(captured.out)


def test_cli_initialize_and_inspect(tmp_path, capsys):
    root = str(tmp_path / ".mllc")
    code, out = _run(capsys, ["--root", root, "initialize"])
    assert code == 0
    assert out["created"] is True

    code, out = _run(capsys, ["--root", root, "inspect"])
    assert code == 0
    assert out["next_recommended_stage"] == "intake"


def test_cli_record_result_then_decide(tmp_path, capsys):
    root = str(tmp_path / ".mllc")
    _run(capsys, ["--root", root, "initialize"])
    _, inspect_out = _run(capsys, ["--root", root, "inspect"])
    seq = inspect_out["last_seq"]

    code, out = _run(
        capsys,
        [
            "--root", root,
            "record-result",
            "--stage", "intake",
            "--content", json.dumps({"conclusion": "fixture"}),
            "--expected-last-seq", str(seq),
        ],
    )
    assert code == 0
    result_id = out["result_id"]

    _, inspect_out = _run(capsys, ["--root", root, "inspect"])
    seq = inspect_out["last_seq"]

    code, out = _run(
        capsys,
        [
            "--root", root,
            "decide",
            "--result-id", result_id,
            "--decision", "aceptar",
            "--decided-by", "data_scientist",
            "--expected-last-seq", str(seq),
        ],
    )
    assert code == 0
    assert out["recorded"] is True


def test_cli_conflict_returns_structured_error_and_nonzero_exit(tmp_path, capsys):
    root = str(tmp_path / ".mllc")
    _run(capsys, ["--root", root, "initialize"])
    code, out = _run(
        capsys,
        [
            "--root", root,
            "record-result",
            "--stage", "intake",
            "--content", "{}",
            "--expected-last-seq", "999",
        ],
    )
    assert code == 1
    assert out["error"] == "conflict"



def test_cli_evaluate_golden_rule_from_a_catalog_file(tmp_path, capsys):
    root = str(tmp_path / ".mllc")
    catalog_path = tmp_path / "catalog.json"
    catalog_path.write_text(
        json.dumps(
            [
                {
                    "id": "integrity-gate",
                    "version": 1,
                    "default_force": "bloqueante",
                    "applicability": {"stage": "intake"},
                    "mechanism": "check_determinista",
                    "status": "active",
                }
            ]
        ),
        encoding="utf-8",
    )

    _run(capsys, ["--root", root, "initialize"])
    _, inspect_out = _run(capsys, ["--root", root, "inspect"])
    seq = inspect_out["last_seq"]
    code, out = _run(
        capsys,
        [
            "--root", root,
            "record-result",
            "--stage", "intake",
            "--content", json.dumps({"conclusion": "fixture"}),
            "--expected-last-seq", str(seq),
        ],
    )
    result_id = out["result_id"]

    _, inspect_out = _run(capsys, ["--root", root, "inspect"])
    seq = inspect_out["last_seq"]
    code, out = _run(
        capsys,
        [
            "--root", root,
            "evaluate-golden-rule",
            "--result-id", result_id,
            "--rule-id", "integrity-gate",
            "--rule-version", "1",
            "--mechanism", "check_determinista",
            "--outcome", "no_cumple",
            "--applicability", json.dumps({"stage": "intake"}),
            "--evidence", json.dumps(["grain not unique"]),
            "--catalog-path", str(catalog_path),
            "--expected-last-seq", str(seq),
        ],
    )
    assert code == 0
    # The effective force comes from the catalog, never from the caller.
    assert out["effective_force"] == "bloqueante"
    assert out["outcome"] == "no_cumple"

    # The failed blocking rule now blocks closing the stage.
    _, inspect_out = _run(capsys, ["--root", root, "inspect"])
    assert result_id in inspect_out["blockers"]
    seq = inspect_out["last_seq"]
    code, out = _run(
        capsys,
        [
            "--root", root,
            "decide",
            "--result-id", result_id,
            "--decision", "aceptar",
            "--decided-by", "data_scientist",
            "--expected-last-seq", str(seq),
        ],
    )
    assert code == 1
    assert out["error"] == "conflict"


def test_cli_evaluate_golden_rule_unknown_rule_is_structured_error(tmp_path, capsys):
    root = str(tmp_path / ".mllc")
    catalog_path = tmp_path / "catalog.json"
    catalog_path.write_text(json.dumps([]), encoding="utf-8")

    _run(capsys, ["--root", root, "initialize"])
    _, inspect_out = _run(capsys, ["--root", root, "inspect"])
    seq = inspect_out["last_seq"]
    code, out = _run(
        capsys,
        [
            "--root", root,
            "record-result",
            "--stage", "intake",
            "--content", json.dumps({"conclusion": "fixture"}),
            "--expected-last-seq", str(seq),
        ],
    )
    result_id = out["result_id"]

    _, inspect_out = _run(capsys, ["--root", root, "inspect"])
    seq = inspect_out["last_seq"]
    code, out = _run(
        capsys,
        [
            "--root", root,
            "evaluate-golden-rule",
            "--result-id", result_id,
            "--rule-id", "does-not-exist",
            "--rule-version", "1",
            "--mechanism", "check_determinista",
            "--outcome", "cumple",
            "--catalog-path", str(catalog_path),
            "--expected-last-seq", str(seq),
        ],
    )
    assert code == 1
    assert out["error"] == "not_found"
