from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

import fetch_schema


def _metadata_frame(table: str = "orders") -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "table_name": table,
                "column_name": "order_id",
                "data_type": "bigint",
                "ordinal_position": 1,
            },
            {
                "table_name": table,
                "column_name": "partition_date",
                "data_type": "date",
                "ordinal_position": 2,
            },
        ]
    )


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def stub_resolved_workgroup(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the mlops_utils_package workgroup resolution used to scope the cache.

    Individual tests override this via monkeypatch when they need to exercise
    resolution failure or a specific resolved value.
    """
    monkeypatch.setattr(fetch_schema, "_resolved_workgroup", lambda: "team-workgroup")


def test_fetch_uses_information_schema_and_writes_v2_cache(tmp_path: Path) -> None:
    calls: list[str] = []

    def query(sql: str) -> pd.DataFrame:
        calls.append(sql)
        assert "information_schema.columns" in sql
        assert "'analytics'" in sql
        return _metadata_frame()

    output = tmp_path / "cache.json"
    assert fetch_schema.fetch_and_save(query, output, ["analytics"], verbose=False) == output
    data = _read(output)

    assert data["version"] == 2
    assert data["scope"] == fetch_schema._cache_scope()
    assert data["schemas"]["analytics"]["method"] == "information_schema"
    assert data["schemas"]["analytics"]["partial"] is False
    assert data["schemas"]["analytics"]["warnings"] == []
    assert data["schemas"]["analytics"]["tables"]["orders"]["column_types"] == {
        "order_id": "bigint",
        "partition_date": "date",
    }
    assert len(calls) == 1


def test_complete_fallback_is_warning_not_partial_failure(tmp_path: Path) -> None:
    def query(sql: str) -> pd.DataFrame:
        if "information_schema.columns" in sql:
            raise RuntimeError("metadata query unavailable")
        if sql.startswith("SHOW TABLES"):
            return pd.DataFrame({"table_name": ["healthy"]})
        if "`healthy`" in sql:
            return pd.DataFrame([["id", "bigint"], ["# Partition Information", ""]])
        raise AssertionError(sql)

    output = tmp_path / "cache.json"
    fetch_schema.fetch_and_save(query, output, ["raw"], verbose=False)
    entry = _read(output)["schemas"]["raw"]

    assert entry["method"] == "show_describe"
    assert entry["partial"] is False
    assert entry["failures"] == []
    assert [warning["stage"] for warning in entry["warnings"]] == ["information_schema"]


def test_fetch_falls_back_and_isolates_broken_tables(tmp_path: Path) -> None:
    def query(sql: str) -> pd.DataFrame:
        if "information_schema.columns" in sql:
            raise RuntimeError("broken Iceberg metadata")
        if sql.startswith("SHOW TABLES"):
            return pd.DataFrame({"table_name": ["healthy", "broken"]})
        if "`broken`" in sql:
            raise RuntimeError("missing metadata")
        if "`healthy`" in sql:
            return pd.DataFrame([["id", "bigint"], ["# Partition Information", ""]])
        raise AssertionError(sql)

    output = tmp_path / "cache.json"
    fetch_schema.fetch_and_save(query, output, ["raw"], verbose=False)
    entry = _read(output)["schemas"]["raw"]

    assert entry["method"] == "show_describe"
    assert entry["partial"] is True
    assert list(entry["tables"]) == ["healthy"]
    assert [failure["stage"] for failure in entry["failures"]] == ["describe"]
    assert [warning["stage"] for warning in entry["warnings"]] == ["information_schema"]


def test_failed_initial_refresh_does_not_publish_empty_cache(tmp_path: Path) -> None:
    def query(sql: str) -> pd.DataFrame:
        raise RuntimeError("unavailable")

    output = tmp_path / "cache.json"
    with pytest.raises(RuntimeError, match="ningún schema"):
        fetch_schema.fetch_and_save(query, output, ["raw"], verbose=False)
    assert not output.exists()


def test_failed_refresh_marks_existing_schema_stale(tmp_path: Path) -> None:
    output = tmp_path / "cache.json"
    fetch_schema.fetch_and_save(
        lambda sql: _metadata_frame("orders"), output, ["analytics"], verbose=False
    )

    def unavailable(sql: str) -> pd.DataFrame:
        raise RuntimeError("unavailable")

    with pytest.raises(RuntimeError, match="ningún schema"):
        fetch_schema.fetch_and_save(unavailable, output, ["analytics"], verbose=False)

    entry = _read(output)["schemas"]["analytics"]
    assert entry["stale"] is True
    assert entry["last_refresh_error"]["stage"] == "schema"
    assert "orders" in entry["tables"]

    retry_calls: list[str] = []

    def recovered(sql: str) -> pd.DataFrame:
        retry_calls.append(sql)
        return _metadata_frame("orders")

    fetch_schema.check_and_refresh(
        output, recovered, max_age_days=14, schemas=["analytics"], verbose=False
    )
    assert retry_calls
    assert _read(output)["schemas"]["analytics"]["stale"] is False


def test_incremental_refresh_preserves_other_schemas(tmp_path: Path) -> None:
    output = tmp_path / "cache.json"
    fetch_schema.fetch_and_save(
        lambda sql: _metadata_frame("orders"), output, ["analytics"], verbose=False
    )
    fetch_schema.fetch_and_save(
        lambda sql: _metadata_frame("events"), output, ["raw"], verbose=False
    )
    assert set(_read(output)["schemas"]) == {"analytics", "raw"}


def test_check_refreshes_only_when_schema_is_stale(tmp_path: Path) -> None:
    output = tmp_path / "cache.json"
    calls: list[str] = []

    def query(sql: str) -> pd.DataFrame:
        calls.append(sql)
        return _metadata_frame()

    fetch_schema.fetch_and_save(query, output, ["analytics"], verbose=False)
    initial_calls = len(calls)
    fetch_schema.check_and_refresh(
        output, query, max_age_days=14, schemas=["analytics"], verbose=False
    )
    assert len(calls) == initial_calls

    fetch_schema.check_and_refresh(
        output, query, max_age_days=0, schemas=["analytics"], verbose=False
    )
    assert len(calls) == initial_calls + 1


def test_search_derives_staleness_from_timestamp(tmp_path: Path) -> None:
    output = tmp_path / "cache.json"
    fetch_schema.fetch_and_save(
        lambda sql: _metadata_frame("customer_orders"),
        output,
        ["analytics"],
        verbose=False,
    )

    fresh = fetch_schema.search_schema(output, "customer")
    assert fresh[0]["schema_stale"] is False

    data = _read(output)
    data["schemas"]["analytics"]["fetched_at"] = (
        datetime.now(timezone.utc) - timedelta(days=15)
    ).isoformat()
    output.write_text(json.dumps(data), encoding="utf-8")

    stale = fetch_schema.search_schema(output, "customer")
    assert stale[0]["schema_stale"] is True

    with pytest.raises(ValueError, match="vacía"):
        fetch_schema.search_schema(output, " ")


def test_cache_scope_mismatch_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "cache.json"
    fetch_schema.fetch_and_save(
        lambda sql: _metadata_frame(), output, ["analytics"], verbose=False
    )
    monkeypatch.setenv("ATHENA_CACHE_SCOPE", "different-environment")

    with pytest.raises(fetch_schema.CacheScopeError, match="no coincide"):
        fetch_schema.search_schema(output, "orders")
    with pytest.raises(fetch_schema.CacheScopeError, match="no coincide"):
        fetch_schema.fetch_and_save(
            lambda sql: _metadata_frame(), output, ["raw"], verbose=False
        )


def test_check_all_schemas_discovers_new_visible_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "cache.json"
    fetch_schema.fetch_and_save(
        lambda sql: _metadata_frame("orders"),
        output,
        ["analytics"],
        verbose=False,
    )

    calls: list[str] = []

    def query(sql: str) -> pd.DataFrame:
        calls.append(sql)
        if sql == "SHOW SCHEMAS":
            return pd.DataFrame({"database_name": ["analytics", "new_schema"]})
        if "'new_schema'" in sql:
            return _metadata_frame("events")
        if "'analytics'" in sql:
            return _metadata_frame("orders")
        raise AssertionError(sql)

    monkeypatch.setattr(fetch_schema, "_load_query", lambda: query)
    monkeypatch.setattr(
        fetch_schema.sys,
        "argv",
        [
            "fetch_schema.py",
            "--check",
            "--all-schemas",
            "--output",
            str(output),
            "--quiet",
        ],
    )

    assert fetch_schema.main() == 0
    schemas = _read(output)["schemas"]
    assert set(schemas) == {"analytics", "new_schema"}
    assert calls[0] == "SHOW SCHEMAS"
    assert any("'new_schema'" in sql for sql in calls)


def test_failed_fallback_preserves_previous_schema(tmp_path: Path) -> None:
    output = tmp_path / "cache.json"
    fetch_schema.fetch_and_save(
        lambda sql: _metadata_frame("orders"), output, ["analytics"], verbose=False
    )

    def no_descriptions(sql: str) -> pd.DataFrame:
        if "information_schema.columns" in sql:
            raise RuntimeError("metadata unavailable")
        if sql.startswith("SHOW TABLES"):
            return pd.DataFrame({"table_name": ["orders"]})
        if sql.startswith("DESCRIBE"):
            raise RuntimeError("description unavailable")
        raise AssertionError(sql)

    with pytest.raises(RuntimeError, match="ningún schema"):
        fetch_schema.fetch_and_save(
            no_descriptions, output, ["analytics"], verbose=False
        )

    entry = _read(output)["schemas"]["analytics"]
    assert entry["stale"] is True
    assert "orders" in entry["tables"]


def test_unscoped_refresh_requires_explicit_scope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    def must_not_query(sql: str) -> pd.DataFrame:
        calls.append(sql)
        raise AssertionError(sql)

    with pytest.raises(ValueError, match="cache está vacío"):
        fetch_schema.check_and_refresh(
            tmp_path / "missing.json", must_not_query, schemas=None, verbose=False
        )
    assert calls == []

    monkeypatch.setattr(
        fetch_schema, "_load_query", lambda: (_ for _ in ()).throw(AssertionError("loaded"))
    )
    monkeypatch.setattr(fetch_schema.sys, "argv", ["fetch_schema.py"])
    with pytest.raises(SystemExit) as exc:
        fetch_schema.main()
    assert exc.value.code == 2



def test_cache_scope_includes_effective_runtime_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ATHENA_CACHE_SCOPE", raising=False)
    monkeypatch.setenv("PROJECT_NAME", "project-a")
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("ATHENA_CATALOG", "catalog-a")

    assert fetch_schema._cache_scope() == (
        "default__project-a__development__team-workgroup__catalog-a"
    )


def test_explicit_cache_scope_is_additive_to_runtime_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ATHENA_CACHE_SCOPE", "shared-readonly-scope")
    monkeypatch.setenv("PROJECT_NAME", "project-a")
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ATHENA_CATALOG", "catalog-a")

    assert fetch_schema._cache_scope() == (
        "shared-readonly-scope__project-a__production__team-workgroup__catalog-a"
    )


def test_cache_scope_fails_without_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ENV", raising=False)

    with pytest.raises(ValueError, match="ENV debe estar configurado"):
        fetch_schema._cache_scope()


def test_cache_scope_propagates_workgroup_resolution_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The resolver, not this skill, decides and fails closed on the workgroup."""
    monkeypatch.setenv("ENV", "development")

    class FakeResolutionError(ValueError):
        pass

    def raise_resolution_error() -> str:
        raise FakeResolutionError("workgroup no disponible")

    monkeypatch.setattr(fetch_schema, "_resolved_workgroup", raise_resolution_error)

    with pytest.raises(FakeResolutionError, match="workgroup no disponible"):
        fetch_schema._cache_scope()



def test_help_does_not_require_athena_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("ENV", raising=False)
    monkeypatch.setattr(fetch_schema.sys, "argv", ["fetch_schema.py", "--help"])

    with pytest.raises(SystemExit) as exc:
        fetch_schema.main()

    assert exc.value.code == 0
