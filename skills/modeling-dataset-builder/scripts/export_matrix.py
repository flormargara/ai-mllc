#!/usr/bin/env python3
"""
Exporta una receta de matriz de modelado (universo + features) a disco, corriendo una query por
snapshot y concatenando — Athena no aguanta todos los snapshots de un train grande de una sola vez.

Agnóstico al proyecto: recibe cualquier receta .sql que use {{ fecha_corte }} como parámetro del
spine (el mismo parámetro que lleva el universo de scoring). Escribe un archivo por snapshot
(part_<fecha>.parquet) bajo --out, un dataset particionado que se levanta con pd.read_parquet("<out>/").

Cliente Athena: el de la skill athena-lake-explorer, que vive en la misma carpeta de skills que esta
(`<skills>/athena-lake-explorer`). Si está en otro lugar, se indica con --athena-skill-dir o con la
variable de entorno ATHENA_LAKE_EXPLORER_DIR. El script no asume ninguna ruta de usuario.

Uso:
    # fechas parseadas del array UNNEST del propio universo:
    python export_matrix.py --recipe receta_train.sql --dates-from universo_train.sql \
        --out <ubicación>/exports/train --format parquet

    # fechas a mano (val / scoring):
    python export_matrix.py --recipe receta_val.sql --dates 2026-06-01,2026-06-08 \
        --out <ubicación>/exports/val --format parquet

    # parámetros extra para el template (además de fecha_corte):
    python export_matrix.py --recipe receta.sql --dates 2026-06-01 --out <ubicación>/exports/x \
        --param horizonte=7 --project-name <proyecto>

    # ver las queries que correría, sin tocar Athena ni escribir nada:
    python export_matrix.py --recipe receta.sql --dates 2026-06-01 --param horizonte=7 --dry-run

Reanudable: --skip-existing salta los snapshots cuyo part ya está en --out.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import re
import sys
from pathlib import Path
from types import ModuleType

ATHENA_SKILL = "athena-lake-explorer"
ATHENA_DIR_ENV = "ATHENA_LAKE_EXPLORER_DIR"


class AthenaNotFound(RuntimeError):
    pass


def athena_skill_candidates(explicit: Path | None) -> list[Path]:
    """Dónde buscar la skill athena-lake-explorer, en orden de prioridad."""
    candidates: list[Path] = []
    if explicit is not None:
        candidates.append(explicit)
    elif os.environ.get(ATHENA_DIR_ENV):
        candidates.append(Path(os.environ[ATHENA_DIR_ENV]))
    else:
        here = Path(__file__)
        # hermana en la carpeta de skills provisionada, vista por la ruta de instalación y por su destino real
        for script in (here.absolute(), here.resolve()):
            sibling = script.parents[2] / ATHENA_SKILL
            if sibling not in candidates:
                candidates.append(sibling)
    return candidates


def load_athena(explicit: Path | None = None) -> ModuleType:
    """Carga athena_query de la skill athena-lake-explorer provisionada (no se duplica su cliente)."""
    candidates = athena_skill_candidates(explicit)
    for skill_dir in candidates:
        module_path = skill_dir / "assets" / "athena_query.py"
        if module_path.is_file():
            spec = importlib.util.spec_from_file_location("athena_query", module_path)
            module = importlib.util.module_from_spec(spec)
            sys.modules["athena_query"] = module
            spec.loader.exec_module(module)
            return module
    searched = ", ".join(str(c) for c in candidates)
    raise AthenaNotFound(
        f"No se encontró la skill {ATHENA_SKILL} (buscada en: {searched}). "
        f"Provisionala junto a esta skill, o indicá su carpeta con --athena-skill-dir "
        f"o la variable {ATHENA_DIR_ENV}."
    )


def parse_dates_from_sql(path: Path) -> list[str]:
    """Extrae las fecha_corte del array de snapshots del universo.

    Acota al bloque UNNEST(ARRAY[...]) para no agarrar fechas de otros CTE (bordes de partición,
    filtros). Si no hay UNNEST, cae a todas las DATE 'YYYY-MM-DD' del archivo.
    """
    sql = path.read_text(encoding="utf-8")
    block = re.search(r"UNNEST\(\s*ARRAY\[(.*?)\]\s*\)", sql, flags=re.S)
    scope = block.group(1) if block else sql
    dates = re.findall(r"DATE\s+'(\d{4}-\d{2}-\d{2})'", scope)
    if not dates:
        raise ValueError(f"No se encontró ninguna DATE 'YYYY-MM-DD' en el array de snapshots de {path}")
    # dedup preservando orden
    seen: dict[str, None] = {}
    for d in dates:
        seen.setdefault(d, None)
    return list(seen)


def parse_kv(params: list[str] | None) -> dict[str, str]:
    kv: dict[str, str] = {}
    for p in params or []:
        if "=" not in p:
            print(f"⚠ param ignorado (esperado key=value): {p!r}", file=sys.stderr)
            continue
        k, v = p.split("=", 1)
        kv[k.strip()] = v.strip()
    return kv


def render(athena: ModuleType, recipe_sql: str, fecha_corte: str, extra: dict[str, str]) -> str:
    """Renderiza la receta para un snapshot con el renderer de athena-lake-explorer."""
    return athena.render_template(recipe_sql, {"fecha_corte": fecha_corte, **extra})


def write_part(df, out_dir: Path, fecha: str, fmt: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    if fmt == "parquet":
        dest = out_dir / f"part_{fecha}.parquet"
        df.to_parquet(dest, index=False)
    else:  # csv
        dest = out_dir / f"part_{fecha}.csv.gz"
        df.to_csv(dest, index=False, compression="gzip")
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--recipe", required=True, type=Path, help="Ruta a la receta .sql (usa {{ fecha_corte }})")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--dates", help="Lista de fecha_corte separadas por coma (YYYY-MM-DD)")
    src.add_argument("--dates-from", type=Path, help="Universo .sql del cual parsear el array de fechas")
    parser.add_argument("--out", type=Path, help="Directorio destino (un part_<fecha> por snapshot). Obligatorio salvo con --dry-run")
    parser.add_argument("--format", choices=["parquet", "csv"], default="parquet", help="Formato de salida (default: parquet)")
    parser.add_argument("--param", action="append", metavar="KEY=VALUE", help="Param extra para el template. Repetible.")
    parser.add_argument("--project-name", help="PROJECT_NAME para mlops_utils")
    parser.add_argument("--skip-existing", action="store_true", help="Saltar snapshots cuyo part ya existe")
    parser.add_argument(
        "--athena-skill-dir",
        type=Path,
        help=f"Carpeta de la skill {ATHENA_SKILL} (default: la hermana de esta skill, o ${ATHENA_DIR_ENV})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Renderiza y valida (solo lectura) la query de cada snapshot, la imprime y termina; no consulta Athena ni escribe",
    )
    args = parser.parse_args()
    if not args.dry_run and args.out is None:
        parser.error("--out es obligatorio salvo con --dry-run")

    if args.project_name:
        os.environ["PROJECT_NAME"] = args.project_name

    try:
        athena = load_athena(args.athena_skill_dir)
        recipe_sql = args.recipe.read_text(encoding="utf-8")
        dates = [d.strip() for d in args.dates.split(",")] if args.dates else parse_dates_from_sql(args.dates_from)
        extra = parse_kv(args.param)

        if args.dry_run:
            for fecha in dates:
                sql = athena.validate_read_only(render(athena, recipe_sql, fecha, extra))
                print(f"-- fecha_corte = {fecha}\n{sql.rstrip()}\n")
            print(f"-- dry-run: {len(dates)} snapshots renderizados y validados; no se consultó Athena", file=sys.stderr)
            return

        print(f"Receta: {args.recipe.name} | {len(dates)} snapshots | formato {args.format} → {args.out}/")
        total = 0
        for i, fecha in enumerate(dates, 1):
            ext = "parquet" if args.format == "parquet" else "csv.gz"
            dest = args.out / f"part_{fecha}.{ext}"
            if args.skip_existing and dest.exists():
                print(f"  [{i}/{len(dates)}] {fecha}: ya existe, saltado")
                continue
            print(f"  [{i}/{len(dates)}] {fecha}: corriendo...", flush=True)
            df = athena.query(render(athena, recipe_sql, fecha, extra))
            dest = write_part(df, args.out, fecha, args.format)
            total += len(df)
            print(f"      {len(df):,} filas → {dest.name}")
    except (AthenaNotFound, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(2)

    print(f"\nListo: {total:,} filas en {args.out}/ (levantar con pd.read_parquet o pd.concat de los part_*)")


if __name__ == "__main__":
    main()
