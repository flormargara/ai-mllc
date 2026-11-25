"""Build, refresh, and search a resilient Athena metadata cache.

Live Athena metadata is authoritative. This cache is an optional discovery
accelerator: schemas refresh independently, writes are atomic, and partial
failures remain visible instead of invalidating healthy metadata.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

CACHE_VERSION = 2
DEFAULT_MAX_AGE_DAYS = 14
_SKIP_SCHEMAS = {"information_schema", "default"}


class CacheScopeError(ValueError):
    """Raised when a cache belongs to a different configured environment."""


def _resolved_workgroup() -> str:
    """Return the workgroup `mlops_utils_package` resolves for this process.

    The resolver, not this skill, decides the workgroup (interactive Space via
    role → sub-squad → SSM, or the framework-injected value in batch). This
    only reads that decision to namespace the local cache.
    """
    from mlops_utils_package.athena_workgroup_resolver import resolve_athena_workgroup

    return resolve_athena_workgroup().resolved_workgroup


def _cache_scope() -> str:
    environment = os.environ.get("ENV", "").strip()
    if not environment:
        raise ValueError("ENV debe estar configurado antes de usar el cache.")
    workgroup = _resolved_workgroup()
    namespace = os.environ.get("ATHENA_CACHE_SCOPE", "").strip() or "default"
    parts = [
        namespace,
        os.environ.get("PROJECT_NAME", "").strip() or "consultas_athena",
        environment,
        workgroup,
        os.environ.get("ATHENA_CATALOG", "").strip() or "AwsDataCatalog",
    ]
    raw = "__".join(parts)
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", raw).strip("._") or "default"


def _cache_root() -> Path:
    xdg_cache = os.environ.get("XDG_CACHE_HOME")
    base = Path(xdg_cache).expanduser() if xdg_cache else Path.home() / ".cache"
    return base / "athena-lake-explorer" / _cache_scope()


def _default_schema_cache_path() -> Path:
    return _cache_root() / "schema-cache.json"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _quote_identifier(value: str) -> str:
    return "`" + value.replace("`", "``") + "`"


def _quote_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _list_schemas(query_fn: Callable) -> list[str]:
    rows = query_fn("SHOW SCHEMAS")
    schemas = [str(value) for value in rows.iloc[:, 0].tolist()]
    return sorted({schema for schema in schemas if schema.lower() not in _SKIP_SCHEMAS})


def _list_tables(query_fn: Callable, schema: str) -> list[str]:
    rows = query_fn(f"SHOW TABLES IN {_quote_identifier(schema)}")
    return [str(value) for value in rows.iloc[:, 0].tolist()]


def _describe_table(query_fn: Callable, schema: str, table: str) -> dict[str, Any]:
    rows = query_fn(f"DESCRIBE {_quote_identifier(schema)}.{_quote_identifier(table)}")
    columns: list[str] = []
    column_types: dict[str, str] = {}
    for _, row in rows.iterrows():
        name = str(row.iloc[0]).strip()
        if not name or name.startswith("#"):
            break
        data_type = str(row.iloc[1]).strip() if len(row) > 1 else "unknown"
        columns.append(name)
        column_types[name] = data_type
    if not columns:
        raise ValueError("DESCRIBE no devolvió columnas")
    return {"columns": columns, "column_types": column_types}


def _information_schema(query_fn: Callable, schema: str) -> dict[str, dict[str, Any]]:
    sql = f"""
SELECT table_name, column_name, data_type, ordinal_position
FROM information_schema.columns
WHERE table_schema = {_quote_literal(schema)}
ORDER BY table_name, ordinal_position
""".strip()
    rows = query_fn(sql)
    tables: dict[str, dict[str, Any]] = {}
    for _, row in rows.iterrows():
        table = str(row["table_name"] if "table_name" in row else row.iloc[0]).strip()
        column = str(row["column_name"] if "column_name" in row else row.iloc[1]).strip()
        data_type = str(row["data_type"] if "data_type" in row else row.iloc[2]).strip()
        if not table or not column:
            continue
        info = tables.setdefault(table, {"columns": [], "column_types": {}})
        info["columns"].append(column)
        info["column_types"][column] = data_type
    return tables


def _fetch_one_schema(
    query_fn: Callable, schema: str, verbose: bool
) -> tuple[
    dict[str, dict[str, Any]],
    list[dict[str, str]],
    list[dict[str, str]],
    str,
]:
    """Fetch one schema, falling back to isolated DESCRIBEs on metadata failure."""
    try:
        return _information_schema(query_fn, schema), [], [], "information_schema"
    except Exception as exc:
        warnings = [{"object": schema, "stage": "information_schema", "error": str(exc)}]
        if verbose:
            print(f"    information_schema falló; usando SHOW/DESCRIBE: {exc}")

    tables = _list_tables(query_fn, schema)
    result: dict[str, dict[str, Any]] = {}
    failures: list[dict[str, str]] = []
    for table in tables:
        try:
            result[table] = _describe_table(query_fn, schema, table)
        except Exception as exc:
            failures.append(
                {"object": f"{schema}.{table}", "stage": "describe", "error": str(exc)}
            )
            if verbose:
                print(f"    ERROR {table}: {exc}")
    if tables and not result:
        raise RuntimeError(
            f"No se pudo describir ninguna de las {len(tables)} tablas visibles en {schema}."
        )
    return result, failures, warnings, "show_describe"


def _atomic_json_dump(payload: dict[str, Any], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=output_path.parent,
            prefix=f".{output_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            temp_path = Path(handle.name)
        os.replace(temp_path, output_path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def _validate_cache(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict) or data.get("version") != CACHE_VERSION:
        raise ValueError(f"El cache debe usar version={CACHE_VERSION}.")
    if not isinstance(data.get("scope"), str) or not isinstance(data.get("schemas"), dict):
        raise ValueError("Cache inválido: faltan scope o schemas.")
    for schema, entry in data["schemas"].items():
        if not isinstance(schema, str) or not isinstance(entry, dict):
            raise ValueError("Cache inválido: estructura de schemas incorrecta.")
        if not isinstance(entry.get("tables"), dict) or not isinstance(entry.get("failures"), list):
            raise ValueError(f"Cache inválido en schema {schema}.")
        if not isinstance(entry.get("warnings", []), list):
            raise ValueError(f"Cache inválido en warnings de {schema}.")
        for table, info in entry["tables"].items():
            if not isinstance(table, str) or not isinstance(info, dict):
                raise ValueError(f"Cache inválido en {schema}.{table}.")
            if not isinstance(info.get("columns"), list) or not isinstance(
                info.get("column_types"), dict
            ):
                raise ValueError(f"Cache inválido en {schema}.{table}.")
    return data


def _read_cache(cache_path: Path) -> dict[str, Any]:
    with cache_path.open(encoding="utf-8") as handle:
        data = _validate_cache(json.load(handle))
    current_scope = _cache_scope()
    if data["scope"] != current_scope:
        raise CacheScopeError(
            f"Cache scope {data['scope']!r} no coincide con el entorno {current_scope!r}."
        )
    return data


def _empty_cache() -> dict[str, Any]:
    return {
        "version": CACHE_VERSION,
        "scope": _cache_scope(),
        "updated_at": None,
        "schemas": {},
    }


def _read_or_empty(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return _empty_cache()
    try:
        return _read_cache(path)
    except CacheScopeError:
        raise
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        return _empty_cache()


def fetch_and_save(
    query_fn: Callable,
    output_path: str | Path | None = None,
    schemas: list[str] | None = None,
    verbose: bool = True,
) -> Path:
    """Refresh selected schemas and merge them into the version-2 cache."""
    output = Path(output_path).expanduser() if output_path is not None else _default_schema_cache_path()
    target_schemas = _list_schemas(query_fn) if schemas is None else list(schemas)
    target_schemas = sorted(
        {schema.strip() for schema in target_schemas if schema.strip().lower() not in _SKIP_SCHEMAS}
    )
    if not target_schemas:
        raise ValueError("No hay schemas para actualizar.")

    cache = _read_or_empty(output)
    successes = 0
    now = _utc_now().isoformat()
    if verbose:
        print(f"Actualizando metadata de schemas: {target_schemas}")

    for schema in target_schemas:
        if verbose:
            print(f"  {schema}/")
        previous = cache["schemas"].get(schema)
        try:
            tables, failures, warnings, method = _fetch_one_schema(query_fn, schema, verbose)
        except Exception as exc:
            failure = {"object": schema, "stage": "schema", "error": str(exc)}
            if previous:
                previous["last_refresh_error"] = failure
                previous["stale"] = True
            else:
                cache["schemas"][schema] = {
                    "fetched_at": None,
                    "method": None,
                    "partial": True,
                    "stale": True,
                    "failures": [failure],
                    "warnings": [],
                    "tables": {},
                }
            if verbose:
                print(f"    ERROR schema: {exc}")
            continue

        cache["schemas"][schema] = {
            "fetched_at": now,
            "method": method,
            "partial": bool(failures),
            "stale": False,
            "failures": failures,
            "warnings": warnings,
            "tables": tables,
        }
        successes += 1
        if verbose:
            print(
                f"    {len(tables)} tablas; {len(failures)} fallos; "
                f"{len(warnings)} warnings"
            )

    if successes == 0:
        if output.is_file() and cache["schemas"]:
            _atomic_json_dump(cache, output)
        raise RuntimeError("No se pudo actualizar ningún schema; cache no actualizado.")

    cache["updated_at"] = now
    _atomic_json_dump(cache, output)
    if verbose:
        print(f"Guardado en: {output.resolve()}")
    return output


def _is_stale(entry: dict[str, Any] | None, now: datetime, max_age_days: int) -> bool:
    if not entry or not entry.get("fetched_at"):
        return True
    try:
        fetched_at = datetime.fromisoformat(entry["fetched_at"])
    except (TypeError, ValueError):
        return True
    if fetched_at.tzinfo is None:
        fetched_at = fetched_at.replace(tzinfo=timezone.utc)
    age_seconds = (now - fetched_at.astimezone(timezone.utc)).total_seconds()
    return age_seconds < 0 or age_seconds >= max_age_days * 86400


def search_schema(cache_path: str | Path, keyword: str) -> list[dict[str, Any]]:
    path = Path(cache_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"Cache no encontrado: {path}")
    term = keyword.strip().lower()
    if not term:
        raise ValueError("La búsqueda no puede estar vacía.")
    cache = _read_cache(path)
    now = _utc_now()

    matches: list[dict[str, Any]] = []
    for schema, entry in cache["schemas"].items():
        schema_stale = bool(entry.get("stale")) or _is_stale(
            entry, now, DEFAULT_MAX_AGE_DAYS
        )
        for table_name, info in entry["tables"].items():
            columns = [str(column) for column in info["columns"]]
            matched_columns = [column for column in columns if term in column.lower()]
            table_match = term in table_name.lower()
            if table_match or matched_columns:
                matches.append(
                    {
                        "schema": schema,
                        "table": f"{schema}.{table_name}",
                        "table_name_match": table_match,
                        "matched_columns": matched_columns,
                        "total_columns": len(columns),
                        "schema_fetched_at": entry.get("fetched_at"),
                        "schema_partial": bool(entry.get("partial")),
                        "schema_stale": schema_stale,
                    }
                )
    return sorted(
        matches,
        key=lambda item: (
            not item["table_name_match"],
            -len(item["matched_columns"]),
            item["table"],
        ),
    )


def check_and_refresh(
    cache_path: str | Path,
    query_fn: Callable,
    max_age_days: int = DEFAULT_MAX_AGE_DAYS,
    schemas: list[str] | None = None,
    output_path: str | Path | None = None,
    verbose: bool = True,
) -> Path:
    """Refresh only missing or stale schemas, preserving healthy cached scopes."""
    if max_age_days < 0:
        raise ValueError("max_age_days debe ser >= 0.")
    path = Path(output_path or cache_path).expanduser()
    cache = _read_or_empty(path)
    if schemas is None:
        target_schemas = list(cache["schemas"])
        if not target_schemas:
            raise ValueError(
                "El cache está vacío; indicá schemas explícitos o usá --all-schemas."
            )
    else:
        target_schemas = list(schemas)
    now = _utc_now()
    stale = [
        schema
        for schema in target_schemas
        if bool(cache["schemas"].get(schema, {}).get("stale"))
        or _is_stale(cache["schemas"].get(schema), now, max_age_days)
    ]
    if not stale:
        if verbose:
            print(f"Cache vigente: {path}")
        return path
    if verbose:
        print(f"Refresh requerido para: {stale}")
    return fetch_and_save(query_fn, output_path=path, schemas=stale, verbose=verbose)


def _load_query() -> Callable:
    module_path = Path(__file__).resolve().parent.parent / "assets" / "athena_query.py"
    if not module_path.is_file():
        raise RuntimeError(f"No se encontró el cliente Athena: {module_path}")
    spec = importlib.util.spec_from_file_location("athena_query", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"No se pudo cargar: {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.query


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Genera, refresca o busca en el cache opcional de metadata Athena."
    )
    parser.add_argument("--output", default=None, help="JSON de cache")
    parser.add_argument("--schemas", nargs="+", metavar="SCHEMA", help="Schemas a incluir")
    parser.add_argument("--all-schemas", action="store_true", help="Todos los schemas visibles")
    parser.add_argument("--quiet", action="store_true", help="Sin progreso")
    parser.add_argument("--search", metavar="KEYWORD", help="Buscar localmente sin conectar a Athena")
    parser.add_argument(
        "--check",
        action="store_true",
        help=f"Refrescar schemas ausentes o con {DEFAULT_MAX_AGE_DAYS}+ días",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.all_schemas and args.schemas:
        parser.error("--all-schemas y --schemas son excluyentes.")

    if args.search:
        try:
            output = args.output or str(_default_schema_cache_path())
            results = search_schema(output, args.search)
        except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
            print(f"Error buscando en cache: {exc}", file=sys.stderr)
            return 1
        if not results:
            print(f"Sin resultados para {args.search!r}")
        for match in results:
            suffix = " [partial/stale]" if match["schema_partial"] or match["schema_stale"] else ""
            print(f"{match['table']}{suffix}")
            if match["matched_columns"]:
                print(f"  columnas: {', '.join(match['matched_columns'][:5])}")
        return 0

    if not args.check and not args.schemas and not args.all_schemas:
        parser.error("indicá --schemas o --all-schemas para actualizar el cache.")

    try:
        output = args.output or str(_default_schema_cache_path())
        query_fn = _load_query()
        selected_schemas = _list_schemas(query_fn) if args.all_schemas else args.schemas
        if args.check:
            check_and_refresh(
                output,
                query_fn,
                schemas=selected_schemas,
                output_path=output,
                verbose=not args.quiet,
            )
        else:
            fetch_and_save(
                query_fn,
                output_path=output,
                schemas=selected_schemas,
                verbose=not args.quiet,
            )
    except Exception as exc:
        print(f"Error actualizando cache: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
