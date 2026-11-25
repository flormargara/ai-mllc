"""The neutral client end to end on DuckDB, with synthetic local files."""

from __future__ import annotations

from pathlib import Path

import pytest

import data_query


@pytest.fixture
def orders(tmp_path: Path) -> Path:
    path = tmp_path / "orders.csv"
    path.write_text("id,amount,status\n1,10.5,paid\n2,20,paid\n3,7,void\n", encoding="utf-8")
    return path


def test_default_engine_is_in_memory_duckdb_and_ready() -> None:
    context = data_query.runtime_context()
    assert context["DATA_ENGINE"] == "duckdb"
    assert context["DATA_DUCKDB_PATH"] is None
    assert context["ready"] is True


def test_files_are_queried_by_path(orders: Path) -> None:
    df = data_query.query(f"SELECT status, count(*) AS n FROM '{orders}' GROUP BY status ORDER BY status")
    assert df.to_dict("records") == [{"status": "paid", "n": 2}, {"status": "void", "n": 1}]


def test_setup_sql_names_sources_as_views(orders: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    setup = tmp_path / "views.sql"
    setup.write_text(f"CREATE VIEW orders AS SELECT * FROM '{orders}';", encoding="utf-8")
    monkeypatch.setenv("DATA_SETUP_SQL", str(setup))

    assert data_query.query("SELECT sum(amount) AS total FROM orders")["total"][0] == pytest.approx(37.5)
    listing = data_query.list_sources("amount")
    assert listing[["table_name", "column_name"]].to_dict("records") == [
        {"table_name": "orders", "column_name": "amount"}
    ]


def test_template_parameters_are_strict(orders: Path, tmp_path: Path) -> None:
    sql_file = tmp_path / "q.sql"
    sql_file.write_text(f"SELECT count(*) AS n FROM '{orders}' WHERE status = '{{{{ status }}}}'", encoding="utf-8")
    assert data_query.query_from_file(sql_file, status="paid")["n"][0] == 2
    with pytest.raises(ValueError, match="Falta parámetro"):
        data_query.query_from_file(sql_file)


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "CREATE TABLE x AS SELECT 1",
        "COPY orders TO 'out.csv'",
        "ATTACH 'other.db'",
        "INSTALL httpfs",
        "SELECT 1; SELECT 2",
        "",
    ],
)
def test_mutating_or_multiple_statements_are_refused(sql: str) -> None:
    with pytest.raises(ValueError):
        data_query.validate_read_only(sql)


def test_keywords_inside_literals_are_not_mutations() -> None:
    assert data_query.validate_read_only("SELECT 'delete me' AS label -- drop\n")


def test_misconfiguration_fails_before_connecting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATA_ENGINE", "sqlalchemy")
    context = data_query.runtime_context()
    assert context["ready"] is False
    assert any("DATA_URL" in error for error in context["errors"])
    with pytest.raises(RuntimeError, match="DATA_URL"):
        data_query.query("SELECT 1")


def test_credentials_in_the_url_are_never_shown(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATA_ENGINE", "sqlalchemy")
    monkeypatch.setenv("DATA_URL", "postgresql://user:secret@host/db")
    assert "secret" not in str(data_query.runtime_context())
