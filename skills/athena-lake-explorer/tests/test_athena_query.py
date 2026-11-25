from __future__ import annotations

import pytest

import athena_query


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "WITH values AS (SELECT 1 AS n) SELECT n FROM values",
        "DESCRIBE analytics.orders",
        "SHOW SCHEMAS",
        "SHOW CREATE VIEW analytics.orders_view",
        "EXPLAIN SELECT * FROM analytics.orders",
        "SELECT table_name FROM information_schema.columns LIMIT 1",
        "SELECT 'DROP TABLE x' AS harmless",
        "-- CREATE is text here\nSELECT 1;",
    ],
)
def test_validate_read_only_accepts_supported_statements(sql: str) -> None:
    assert athena_query.validate_read_only(sql) == sql


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "DROP TABLE analytics.orders",
        "SHOW CREATE TABLE analytics.orders",
        "CREATE TABLE x AS SELECT 1",
        "WITH deleted AS (DELETE FROM x RETURNING *) SELECT * FROM deleted",
        "EXPLAIN DELETE FROM analytics.orders",
        "UNLOAD (SELECT 1) TO 's3://bucket/path'",
        "SELECT 1; SELECT 2",
        "SELECT 1;;",
    ],
)
def test_validate_read_only_rejects_unsafe_or_invalid_statements(sql: str) -> None:
    with pytest.raises(ValueError):
        athena_query.validate_read_only(sql)


def test_render_template_is_strict() -> None:
    assert (
        athena_query.render_template(
            "SELECT * FROM analytics.orders WHERE dt = '{{ cutoff }}'", {"cutoff": "2026-09-01"}
        )
        == "SELECT * FROM analytics.orders WHERE dt = '2026-09-01'"
    )
    with pytest.raises(ValueError, match="Falta parámetro"):
        athena_query.render_template("SELECT '{{ missing }}'")


@pytest.mark.parametrize(
    "unsafe_sql",
    [
        "INSERT INTO analytics.orders VALUES (1)",
        "UPDATE analytics.orders SET status = 'x'",
        "DELETE FROM analytics.orders",
        "MERGE INTO analytics.orders USING source ON true WHEN MATCHED THEN DELETE",
        "CREATE TABLE analytics.copy AS SELECT 1",
        "SHOW CREATE TABLE analytics.orders",
        "ALTER TABLE analytics.orders ADD COLUMNS (x integer)",
        "DROP TABLE analytics.orders",
        "TRUNCATE TABLE analytics.orders",
        "CALL system.procedure()",
        "GRANT SELECT ON analytics.orders TO role",
        "REVOKE SELECT ON analytics.orders FROM role",
        "UNLOAD (SELECT 1) TO 's3://bucket/path'",
        "EXPLAIN ANALYZE EXECUTE prepared_write",
        "MSCK REPAIR TABLE analytics.orders",
        "EXPLAIN DELETE FROM analytics.orders",
        "WITH deleted AS (DELETE FROM analytics.orders RETURNING *) SELECT * FROM deleted",
    ],
)
def test_mutating_sql_never_loads_backend(
    unsafe_sql: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend_loaded = False

    def fail_if_loaded():
        nonlocal backend_loaded
        backend_loaded = True
        raise AssertionError("Athena backend must not load for mutating SQL")

    monkeypatch.setattr(athena_query, "_get_reader", fail_if_loaded)
    with pytest.raises(ValueError):
        athena_query.query(unsafe_sql)
    assert backend_loaded is False


def test_runtime_context_requires_valid_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ENV", raising=False)

    context = athena_query.runtime_context()

    assert context["ENV"] is None
    assert context["ready"] is False
    assert "ENV debe ser development o production" in context["errors"]
    assert "ATHENA_WORKGROUP" not in context


def test_missing_context_fails_before_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ENV", raising=False)
    backend_loaded = False

    def fail_if_loaded():
        nonlocal backend_loaded
        backend_loaded = True
        raise AssertionError("backend loaded")

    monkeypatch.setattr(athena_query, "_get_reader", fail_if_loaded)

    with pytest.raises(RuntimeError, match="Contexto Athena inválido"):
        athena_query.query("SELECT 1")
    assert backend_loaded is False


def test_runtime_context_accepts_explicit_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENV", "development")
    monkeypatch.delenv("PROJECT_NAME", raising=False)

    context = athena_query.validate_runtime_context()

    assert context["ready"] is True
    assert context["PROJECT_NAME"] == "consultas_athena"


def test_query_delegates_workgroup_resolution_to_mlops_utils(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """This skill must not resolve or validate the workgroup itself."""
    calls: list[str] = []
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setattr(athena_query, "_get_reader", lambda: calls.append)

    athena_query.query("SELECT 1")

    assert calls == ["SELECT 1"]


def test_query_propagates_workgroup_resolution_errors_from_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """mlops_utils_package owns workgroup fail-closed errors; we must not mask them."""
    monkeypatch.setenv("ENV", "development")

    class FakeResolutionError(RuntimeError):
        pass

    def raising_reader(sql: str):
        raise FakeResolutionError("La ejecución batch no recibió un workgroup inyectado.")

    monkeypatch.setattr(athena_query, "_get_reader", lambda: raising_reader)

    with pytest.raises(FakeResolutionError, match="workgroup inyectado"):
        athena_query.query("SELECT 1")


def test_query_calls_backend_after_all_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setattr(athena_query, "_get_reader", lambda: calls.append)

    athena_query.query("SELECT 1")

    assert calls == ["SELECT 1"]
