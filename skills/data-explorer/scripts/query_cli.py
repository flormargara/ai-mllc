"""Inspect the data configuration, list sources, or execute one read-only query.

Examples:
    python query_cli.py --show-context
    python query_cli.py --list-sources --search orders
    python query_cli.py "DESCRIBE orders" --max-rows 50
    python query_cli.py --file query.sql --param cutoff=2026-09-01
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Callable


def _load_client() -> tuple[Callable, Callable, Callable, Callable]:
    skill_assets = Path(__file__).resolve().parent.parent / "assets"
    sys.path.insert(0, str(skill_assets))
    from data_query import list_sources, query, render_template, runtime_context

    return query, render_template, runtime_context, list_sources


def _parse_params(raw_params: list[str]) -> dict[str, str]:
    params: dict[str, str] = {}
    for raw in raw_params:
        if "=" not in raw:
            raise ValueError(f"Parámetro inválido {raw!r}; formato esperado: KEY=VALUE.")
        key, value = raw.split("=", 1)
        key = key.strip()
        if not key:
            raise ValueError(f"Parámetro inválido {raw!r}; KEY no puede estar vacío.")
        if key in params:
            raise ValueError(f"Parámetro duplicado: {key}.")
        params[key] = value.strip()
    return params


def _read_sql(inline_sql: str | None, file_path: str | None) -> str:
    if file_path is None:
        return inline_sql or ""
    path = Path(file_path)
    if not path.is_file():
        raise ValueError(f"Archivo SQL no encontrado: {path}")
    return path.read_text(encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Muestra la configuración de datos, lista fuentes o ejecuta una query read-only."
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("sql", nargs="?", metavar="SQL", help="SQL inline entre comillas")
    source.add_argument("--file", "-f", metavar="FILE", help="Archivo .sql")
    parser.add_argument(
        "--show-context",
        action="store_true",
        help="Mostrar configuración efectiva sin conectar a la fuente",
    )
    parser.add_argument(
        "--list-sources",
        action="store_true",
        help="Listar tablas y vistas con sus columnas y tipos",
    )
    parser.add_argument(
        "--search",
        metavar="TEXTO",
        help="Con --list-sources: filtrar por nombre de tabla o columna",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json", "csv"],
        default="text",
        help="Formato de salida (default: text)",
    )
    parser.add_argument(
        "--max-rows",
        type=int,
        default=200,
        metavar="N",
        help="Máximo de filas impresas (default: 200)",
    )
    parser.add_argument(
        "--allow-truncated",
        action="store_true",
        help="Aceptar salida JSON/CSV parcial cuando supera --max-rows",
    )
    parser.add_argument(
        "--param",
        "-p",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="Parámetro Jinja2 para {{ KEY }}; repetible.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.max_rows < 1:
        parser.error("--max-rows debe ser >= 1.")
    if (args.show_context or args.list_sources) and (args.sql is not None or args.file is not None):
        parser.error("--show-context y --list-sources no aceptan SQL ni --file.")
    if not (args.show_context or args.list_sources) and args.sql is None and args.file is None:
        parser.error("indicá SQL, --file, --list-sources o --show-context.")
    if args.search and not args.list_sources:
        parser.error("--search solo se usa con --list-sources.")

    try:
        query_fn, render_template, context_fn, list_fn = _load_client()
    except Exception as exc:
        print(f"Error cargando cliente: {exc}", file=sys.stderr)
        return 1

    if args.show_context:
        print(json.dumps(context_fn(), ensure_ascii=False, indent=2))
        return 0

    try:
        if args.list_sources:
            df = list_fn(args.search)
        else:
            sql = _read_sql(args.sql, args.file)
            params = _parse_params(args.param)
            df = query_fn(render_template(sql, params))
    except Exception as exc:
        print(f"Error ejecutando query: {exc}", file=sys.stderr)
        return 1

    truncated = len(df.index) > args.max_rows
    if truncated and args.format in {"json", "csv"} and not args.allow_truncated:
        print(
            f"Resultado de {len(df.index)} filas supera --max-rows={args.max_rows}; "
            "aumentá el límite o usá --allow-truncated explícitamente.",
            file=sys.stderr,
        )
        return 2
    output = df.head(args.max_rows)
    if args.format == "json":
        print(output.to_json(orient="records", force_ascii=False, indent=2))
    elif args.format == "csv":
        print(output.to_csv(index=False), end="")
    else:
        print(output.to_string(index=False))
    if truncated:
        print(
            f"Resultado truncado: se imprimieron {args.max_rows} de {len(df.index)} filas.",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
