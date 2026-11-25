from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

import query_cli


def test_parse_params_requires_unique_key_value_pairs() -> None:
    assert query_cli._parse_params(["cutoff=2026-09-01", "segment=retail"]) == {
        "cutoff": "2026-09-01",
        "segment": "retail",
    }
    with pytest.raises(ValueError, match="formato esperado"):
        query_cli._parse_params(["cutoff"])
    with pytest.raises(ValueError, match="duplicado"):
        query_cli._parse_params(["cutoff=a", "cutoff=b"])


def test_read_sql_preserves_positional_and_file_contract(tmp_path: Path) -> None:
    assert query_cli._read_sql("SELECT 1", None) == "SELECT 1"
    sql_file = tmp_path / "query.sql"
    sql_file.write_text("SELECT '{{ value }}'", encoding="utf-8")
    assert query_cli._read_sql(None, str(sql_file)) == "SELECT '{{ value }}'"
    with pytest.raises(ValueError, match="no encontrado"):
        query_cli._read_sql(None, str(tmp_path / "missing.sql"))


def _context() -> dict[str, object]:
    return {
        "ENV": "development",
        "PROJECT_NAME": "consultas_athena",
        "ATHENA_CATALOG": "AwsDataCatalog",
        "ready": True,
        "errors": [],
    }


def test_main_renders_executes_and_prints_json(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    executed: list[str] = []

    def render(sql: str, params: dict[str, str]) -> str:
        assert params == {"cutoff": "2026-09-01"}
        return sql.replace("{{ cutoff }}", params["cutoff"])

    def run(sql: str) -> pd.DataFrame:
        executed.append(sql)
        return pd.DataFrame([{"answer": 1}])

    monkeypatch.setattr(query_cli, "_load_client", lambda: (run, render, _context))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "query_cli.py",
            "SELECT '{{ cutoff }}'",
            "--param",
            "cutoff=2026-09-01",
            "--format",
            "json",
        ],
    )

    assert query_cli.main() == 0
    assert executed == ["SELECT '2026-09-01'"]
    assert '"answer":1' in capsys.readouterr().out


def test_show_context_never_executes_query(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    executed: list[str] = []
    monkeypatch.setattr(
        query_cli,
        "_load_client",
        lambda: (executed.append, lambda sql, params: sql, _context),
    )
    monkeypatch.setattr(sys, "argv", ["query_cli.py", "--show-context"])

    assert query_cli.main() == 0
    output = capsys.readouterr().out
    assert '"ENV": "development"' in output
    assert '"ready": true' in output
    assert executed == []


def test_parser_no_longer_exposes_workgroup_env_or_project_name_overrides() -> None:
    """Overrides were removed: mlops_utils_package owns workgroup resolution end to end."""
    parser = query_cli.build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["--workgroup", "explicit-workgroup"])
    with pytest.raises(SystemExit):
        parser.parse_args(["--env", "production"])
    with pytest.raises(SystemExit):
        parser.parse_args(["--project-name", "custom-project"])


def test_main_truncates_printed_rows(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    frame = pd.DataFrame({"n": [1, 2, 3]})
    monkeypatch.setattr(
        query_cli,
        "_load_client",
        lambda: (lambda sql: frame, lambda sql, params: sql, _context),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "query_cli.py",
            "SELECT 1",
            "--max-rows",
            "2",
            "--format",
            "csv",
            "--allow-truncated",
        ],
    )

    assert query_cli.main() == 0
    captured = capsys.readouterr()
    assert captured.out == "n\n1\n2\n"
    assert "2 de 3" in captured.err


def test_machine_output_refuses_implicit_truncation(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    frame = pd.DataFrame({"n": [1, 2, 3]})
    monkeypatch.setattr(
        query_cli,
        "_load_client",
        lambda: (lambda sql: frame, lambda sql, params: sql, _context),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["query_cli.py", "SELECT 1", "--max-rows", "2", "--format", "json"],
    )

    assert query_cli.main() == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "--allow-truncated" in captured.err



def test_csv_output_also_refuses_implicit_truncation(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    frame = pd.DataFrame({"n": [1, 2, 3]})
    monkeypatch.setattr(
        query_cli,
        "_load_client",
        lambda: (lambda sql: frame, lambda sql, params: sql, _context),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["query_cli.py", "SELECT 1", "--max-rows", "2", "--format", "csv"],
    )

    assert query_cli.main() == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "--allow-truncated" in captured.err
