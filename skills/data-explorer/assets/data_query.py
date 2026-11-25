"""Read-only SQL client used by data-explorer.

SQL is rendered with Jinja2 (``StrictUndefined``) and checked locally before any
engine is loaded. The engine comes from the environment, so the same skill runs
against local files or a database without changing a line:

``DATA_ENGINE``
    ``duckdb`` (default) or ``sqlalchemy``.
``DATA_DUCKDB_PATH``
    DuckDB database file, opened read-only. Unset means an in-memory database,
    where files are queried by path: ``SELECT * FROM 'data/orders.parquet'``.
``DATA_SETUP_SQL``
    DuckDB only: a project-owned ``.sql`` file run before each query, typically
    ``CREATE VIEW orders AS SELECT * FROM 'data/orders/*.parquet';``. It is the
    project's naming of its sources, so it is not subject to the read-only check.
``DATA_URL``
    ``sqlalchemy`` only: the connection URL (Postgres, BigQuery, Snowflake, ...).
    The driver for that URL must be installed in the environment.

The project's local constitution (Tooling section) says which values apply.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Mapping

from jinja2 import Environment, StrictUndefined, TemplateSyntaxError, UndefinedError

ENGINES = ("duckdb", "sqlalchemy")

_JINJA_ENV = Environment(undefined=StrictUndefined)
_ALLOWED_STATEMENTS = {"SELECT", "WITH", "DESCRIBE", "SHOW", "EXPLAIN", "SUMMARIZE", "FROM"}
_MUTATING_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|MERGE|UPSERT|CREATE|ALTER|DROP|TRUNCATE|CALL|GRANT|REVOKE|"
    r"UNLOAD|MSCK|EXECUTE|COPY|ATTACH|DETACH|INSTALL|LOAD|EXPORT|IMPORT|PRAGMA|SET|VACUUM|CHECKPOINT)\b",
    re.IGNORECASE,
)
_LEADING_TRIVIA = re.compile(r"^(?:\s+|--[^\n]*(?:\n|$)|/\*.*?\*/)*", re.DOTALL)


def runtime_context() -> dict[str, Any]:
    """Effective configuration, checked without opening a connection."""
    engine = os.environ.get("DATA_ENGINE", "").strip().lower() or "duckdb"
    errors: list[str] = []
    context: dict[str, Any] = {"DATA_ENGINE": engine}
    if engine not in ENGINES:
        errors.append(f"DATA_ENGINE debe ser uno de {', '.join(ENGINES)}")
    if engine == "duckdb":
        db_path = os.environ.get("DATA_DUCKDB_PATH", "").strip()
        setup = os.environ.get("DATA_SETUP_SQL", "").strip()
        context["DATA_DUCKDB_PATH"] = db_path or None
        context["DATA_SETUP_SQL"] = setup or None
        if db_path and not Path(db_path).is_file():
            errors.append(f"DATA_DUCKDB_PATH no existe: {db_path}")
        if setup and not Path(setup).is_file():
            errors.append(f"DATA_SETUP_SQL no existe: {setup}")
    elif engine == "sqlalchemy":
        url = os.environ.get("DATA_URL", "").strip()
        # Never print credentials: keep only the dialect.
        context["DATA_URL"] = (url.split("://", 1)[0] + "://…") if url else None
        if not url:
            errors.append("DATA_URL es obligatorio con DATA_ENGINE=sqlalchemy")
    context["ready"] = not errors
    context["errors"] = errors
    return context


def _validated_context() -> dict[str, Any]:
    context = runtime_context()
    if context["errors"]:
        raise RuntimeError(
            "Configuración de datos inválida: " + "; ".join(context["errors"]) +
            ". Ejecutá query_cli.py --show-context y revisá la sección Tooling de la constitución local."
        )
    return context


def _strip_literals_and_comments(sql: str) -> str:
    pattern = re.compile(
        r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|--[^\n]*(?:\n|$)|/\*.*?\*/",
        re.DOTALL,
    )
    return pattern.sub(" ", sql)


def validate_read_only(sql: str) -> str:
    """Check that ``sql`` is one non-mutating statement.

    A safety check, not proof that the engine can execute the statement.
    """
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("La query SQL está vacía.")
    statement = _LEADING_TRIVIA.sub("", sql)
    match = re.match(r"([A-Za-z]+)", statement)
    keyword = match.group(1).upper() if match else ""
    if keyword not in _ALLOWED_STATEMENTS:
        allowed = ", ".join(sorted(_ALLOWED_STATEMENTS))
        raise ValueError(f"Solo se permite SQL read-only ({allowed}); recibido: {keyword or 'desconocido'}.")
    structural = _strip_literals_and_comments(statement).strip()
    body = structural[:-1].rstrip() if structural.endswith(";") else structural
    if ";" in body:
        raise ValueError("Solo se permite una sentencia SQL por ejecución.")
    if _MUTATING_KEYWORDS.search(structural):
        raise ValueError("La query contiene una operación mutante no permitida.")
    return sql


def render_template(sql: str, params: Mapping[str, Any] | None = None) -> str:
    """Render Jinja2 SQL and fail locally on missing variables or bad syntax."""
    try:
        return _JINJA_ENV.from_string(sql).render(**dict(params or {}))
    except TemplateSyntaxError as exc:
        raise ValueError(f"Error de sintaxis en el template SQL: {exc}") from exc
    except UndefinedError as exc:
        raise ValueError(f"Falta parámetro en la query: {exc}") from exc


def _query_duckdb(sql: str, context: Mapping[str, Any]):
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError("duckdb no está instalado: pip install duckdb") from exc
    db_path = context.get("DATA_DUCKDB_PATH")
    con = duckdb.connect(db_path, read_only=True) if db_path else duckdb.connect()
    try:
        setup = context.get("DATA_SETUP_SQL")
        if setup:
            con.execute(Path(setup).read_text(encoding="utf-8"))
        return con.execute(sql).df()
    finally:
        con.close()


def _query_sqlalchemy(sql: str):
    try:
        import pandas as pd
        from sqlalchemy import create_engine, text
    except ImportError as exc:
        raise RuntimeError("sqlalchemy no está instalado: pip install sqlalchemy y el driver de la base") from exc
    engine = create_engine(os.environ["DATA_URL"])
    try:
        with engine.connect() as con:
            return pd.read_sql(text(sql), con)
    finally:
        engine.dispose()


def query(sql: str):
    """Execute one read-only statement and return a pandas DataFrame."""
    validated = validate_read_only(sql)
    context = _validated_context()
    if context["DATA_ENGINE"] == "duckdb":
        return _query_duckdb(validated, context)
    return _query_sqlalchemy(validated)


def query_from_file(sql_file_path: str | Path, **params: Any):
    """Render and execute one read-only Jinja2 SQL file."""
    return query(render_template(Path(sql_file_path).read_text(encoding="utf-8"), params))


def list_sources(search: str | None = None):
    """Tables and views visible to the engine, with their columns and types."""
    context = _validated_context()
    if context["DATA_ENGINE"] == "duckdb":
        sql = (
            "SELECT table_schema, table_name, column_name, data_type "
            "FROM information_schema.columns "
            "WHERE table_schema NOT IN ('information_schema', 'pg_catalog') "
            "ORDER BY table_schema, table_name, ordinal_position"
        )
        df = _query_duckdb(sql, context)
    else:
        import pandas as pd
        from sqlalchemy import create_engine, inspect

        engine = create_engine(os.environ["DATA_URL"])
        try:
            inspector = inspect(engine)
            rows = []
            for schema in inspector.get_schema_names():
                if schema in ("information_schema", "pg_catalog"):
                    continue
                for table in inspector.get_table_names(schema=schema) + inspector.get_view_names(schema=schema):
                    for col in inspector.get_columns(table, schema=schema):
                        rows.append((schema, table, col["name"], str(col["type"])))
            df = pd.DataFrame(rows, columns=["table_schema", "table_name", "column_name", "data_type"])
        finally:
            engine.dispose()
    if search:
        pattern = search.lower()
        mask = (
            df["table_name"].str.lower().str.contains(pattern, regex=False)
            | df["column_name"].str.lower().str.contains(pattern, regex=False)
        )
        df = df[mask]
    return df.reset_index(drop=True)
