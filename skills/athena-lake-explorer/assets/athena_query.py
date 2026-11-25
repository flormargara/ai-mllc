"""Read-only Athena client used by athena-lake-explorer.

SQL is rendered and checked locally. Runtime configuration (`ENV`,
`PROJECT_NAME`) is validated before the Athena backend is imported. The
Athena workgroup is not read or validated here: `mlops_utils_package`
resolves it internally from the execution context (interactive Space via
role → sub-squad → SSM, or the framework-injected value in batch) and fails
closed on its own if no workgroup is usable.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Mapping

from jinja2 import Environment, StrictUndefined, TemplateSyntaxError, UndefinedError

DEFAULT_PROJECT_NAME = "consultas_athena"
DEFAULT_CATALOG = "AwsDataCatalog"
_ALLOWED_ENVS = {"development", "production"}

_JINJA_ENV = Environment(undefined=StrictUndefined)
_ALLOWED_STATEMENTS = {"SELECT", "WITH", "DESCRIBE", "SHOW", "EXPLAIN"}
_MUTATING_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|MERGE|CREATE|ALTER|DROP|TRUNCATE|CALL|GRANT|REVOKE|UNLOAD|MSCK|EXECUTE)\b",
    re.IGNORECASE,
)
_LEADING_TRIVIA = re.compile(r"^(?:\s+|--[^\n]*(?:\n|$)|/\*.*?\*/)*", re.DOTALL)
_SHOW_CREATE_TABLE = re.compile(r"^SHOW\s+CREATE\s+TABLE\b", re.IGNORECASE)
_SHOW_CREATE_VIEW = re.compile(r"^SHOW\s+CREATE\s+VIEW\b", re.IGNORECASE)


def runtime_context() -> dict[str, Any]:
    """Return effective local configuration without loading or querying Athena.

    The Athena workgroup is deliberately absent here: it is resolved by
    `mlops_utils_package` from the execution context, not from local
    configuration this skill controls or validates.
    """
    environment = os.environ.get("ENV", "").strip()
    project_name = os.environ.get("PROJECT_NAME", "").strip() or DEFAULT_PROJECT_NAME
    catalog = os.environ.get("ATHENA_CATALOG", "").strip() or DEFAULT_CATALOG
    errors: list[str] = []
    if environment not in _ALLOWED_ENVS:
        errors.append("ENV debe ser development o production")
    return {
        "ENV": environment or None,
        "PROJECT_NAME": project_name,
        "ATHENA_CATALOG": catalog,
        "ready": not errors,
        "errors": errors,
    }


def validate_runtime_context() -> dict[str, Any]:
    """Fail closed on ambiguous local configuration and return the context."""
    context = runtime_context()
    if context["errors"]:
        details = "; ".join(context["errors"])
        raise RuntimeError(
            f"Contexto Athena inválido: {details}. "
            "Ejecutá query_cli.py --show-context y configurá los valores explícitamente."
        )
    os.environ["PROJECT_NAME"] = str(context["PROJECT_NAME"])
    return context


def _sql_without_literals_or_comments(sql: str) -> str:
    """Blank strings and comments before conservative structural checks."""
    pattern = re.compile(
        r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|--[^\n]*(?:\n|$)|/\*.*?\*/",
        re.DOTALL,
    )
    return pattern.sub(" ", sql)


def validate_read_only(sql: str) -> str:
    """Check that SQL is one non-mutating Athena statement.

    This is a safety check, not proof that Athena can execute the statement.
    """
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("La query SQL está vacía.")

    statement = _LEADING_TRIVIA.sub("", sql)
    match = re.match(r"([A-Za-z]+)", statement)
    keyword = match.group(1).upper() if match else ""
    if keyword not in _ALLOWED_STATEMENTS:
        allowed = ", ".join(sorted(_ALLOWED_STATEMENTS))
        raise ValueError(
            f"Solo se permite SQL read-only ({allowed}); recibido: {keyword or 'desconocido'}."
        )

    structural_sql = _sql_without_literals_or_comments(statement).strip()
    sql_without_terminal = (
        structural_sql[:-1].rstrip() if structural_sql.endswith(";") else structural_sql
    )
    if ";" in sql_without_terminal:
        raise ValueError("Solo se permite una sentencia SQL por ejecución.")

    if keyword == "SHOW" and _SHOW_CREATE_TABLE.match(structural_sql):
        raise ValueError(
            "SHOW CREATE TABLE no está disponible para este rol; "
            "usá DESCRIBE o information_schema.columns."
        )

    safety_sql = structural_sql
    if keyword == "SHOW" and _SHOW_CREATE_VIEW.match(structural_sql):
        safety_sql = _SHOW_CREATE_VIEW.sub("SHOW VIEW", structural_sql, count=1)
    if _MUTATING_KEYWORDS.search(safety_sql):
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


def _get_reader():
    """Load the configured backend after local checks have completed."""
    try:
        from mlops_utils_package.mlops_utils import read_query_to_df
    except ImportError as exc:
        raise RuntimeError(
            "mlops_utils_package no está disponible en este entorno. "
            "Configurá un entorno con acceso a Athena o contactá al equipo de plataforma."
        ) from exc
    return read_query_to_df


def query(sql: str):
    """Execute one read-only SQL statement and return a pandas DataFrame."""
    validated_sql = validate_read_only(sql)
    validate_runtime_context()
    return _get_reader()(validated_sql)


def query_from_file(sql_file_path: str | Path, **params: Any):
    """Render and execute one read-only Jinja2 SQL file."""
    path = Path(sql_file_path)
    sql = path.read_text(encoding="utf-8")
    rendered_sql = render_template(sql, params)
    return query(rendered_sql)
