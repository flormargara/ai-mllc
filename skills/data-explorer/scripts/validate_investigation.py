"""Validate durable artifacts produced by data-explorer.

The validator reads a declarative evidence ledger. It never executes files from
the investigation directory.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zlib
from collections import defaultdict
from pathlib import Path
from typing import Any

from markdown_it import MarkdownIt

_REQUIRED_FILES = ("SCOUT.md", "QUERIES.md", "REPORT.md", "evidence.json")
_QUERY_PATTERN = re.compile(r"query_\d+_[A-Za-z0-9_.-]+\.sql")
_REPORT_CLAIM_PATTERN = re.compile(r"<!--\s*claim:\s*([A-Za-z0-9_.-]+)\s*-->")
_SCOUT_CLAIM_PATTERN = re.compile(r"\[claim:([A-Za-z0-9_.-]+)\]")
_IMAGE_SUFFIXES = {".png", ".svg"}
_RESULT_SUFFIXES = {".csv", ".parquet", ".json", ".jsonl"}
_ALLOWED_PROVENANCE = {"Confirmed", "Observed"}
_MARKDOWN = MarkdownIt("commonmark")


def _markdown_signals(text: str) -> dict[str, Any]:
    """Extract active links, images, and claim markers from a Markdown AST."""
    links: list[str] = []
    images: list[str] = []
    report_claims: list[str] = []
    report_claim_contexts: dict[str, list[str]] = defaultdict(list)
    scout_claims: list[str] = []
    readings: list[list[str]] = []
    active_reading: int | None = None
    pending_heading: int | None = None
    last_block_text: str = ""

    for token in _MARKDOWN.parse(text):
        if token.type == "heading_open":
            pending_heading = int(token.tag[1:])
            if pending_heading <= 3:
                active_reading = None
            continue
        if token.type == "inline":
            is_heading = pending_heading is not None
            if pending_heading is not None:
                if pending_heading == 3 and token.content.strip().casefold() in {
                    "reading",
                    "lectura",
                }:
                    readings.append([])
                    active_reading = len(readings) - 1
                pending_heading = None
            visible_text: list[str] = []
            for child in token.children or []:
                if child.type == "link_open":
                    target = child.attrGet("href")
                    if target:
                        links.append(target)
                elif child.type == "image":
                    target = child.attrGet("src")
                    if target:
                        images.append(target)
                    visible_text.append(child.content)
                elif child.type == "text":
                    visible_text.append(child.content)
                    scout_claims.extend(_SCOUT_CLAIM_PATTERN.findall(child.content))
                elif child.type == "code_inline":
                    visible_text.append(child.content)
                elif child.type in {"softbreak", "hardbreak"}:
                    visible_text.append(" ")
                elif child.type == "html_inline":
                    claim_ids = _REPORT_CLAIM_PATTERN.findall(child.content)
                    report_claims.extend(claim_ids)
                    for claim_id in claim_ids:
                        report_claim_contexts[claim_id].append("".join(visible_text))
                    if active_reading is not None:
                        readings[active_reading].extend(claim_ids)
            if not is_heading:
                last_block_text = "".join(visible_text)
            continue
        if token.type == "html_block":
            claim_ids = _REPORT_CLAIM_PATTERN.findall(token.content)
            report_claims.extend(claim_ids)
            # A claim marker alone on its own line parses as an html_block. It
            # documents the visible text that immediately precedes it, so attach
            # the last preceding paragraph rather than an empty context.
            for claim_id in claim_ids:
                report_claim_contexts[claim_id].append(last_block_text)
            if active_reading is not None:
                readings[active_reading].extend(claim_ids)

    return {
        "links": links,
        "images": images,
        "report_claims": report_claims,
        "report_claim_contexts": dict(report_claim_contexts),
        "scout_claims": scout_claims,
        "readings": readings,
    }


def _local_target(root: Path, raw_target: str) -> Path | None:
    target = raw_target.strip().split("#", 1)[0]
    if not target or target.startswith(("#", "http://", "https://", "s3://")):
        return None
    return root / target


def _validate_png(path: Path) -> bool:
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return False
    offset = 8
    seen_ihdr = False
    seen_iend = False
    idat = bytearray()
    while offset + 12 <= len(data):
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        kind = data[offset + 4 : offset + 8]
        end = offset + 12 + length
        if end > len(data):
            return False
        payload = data[offset + 8 : offset + 8 + length]
        expected_crc = struct.unpack(">I", data[offset + 8 + length : end])[0]
        if zlib.crc32(kind + payload) & 0xFFFFFFFF != expected_crc:
            return False
        if kind == b"IHDR":
            if length != 13:
                return False
            width, height, bit_depth, color_type, compression, filter_method, interlace = struct.unpack(
                ">IIBBBBB", payload
            )
            allowed_depths = {
                0: {1, 2, 4, 8, 16},
                2: {8, 16},
                3: {1, 2, 4, 8},
                4: {8, 16},
                6: {8, 16},
            }
            seen_ihdr = (
                width > 0
                and height > 0
                and bit_depth in allowed_depths.get(color_type, set())
                and compression == 0
                and filter_method == 0
                and interlace in {0, 1}
            )
        elif kind == b"IDAT":
            idat.extend(payload)
        elif kind == b"IEND":
            seen_iend = True
            break
        offset = end
    if not (seen_ihdr and seen_iend and idat):
        return False
    try:
        zlib.decompress(bytes(idat))
    except zlib.error:
        return False
    return True


def _valid_image(path: Path) -> bool:
    try:
        if path.suffix.lower() == ".png":
            return _validate_png(path)
        if path.suffix.lower() == ".svg":
            root = ET.parse(path).getroot()
            if root.tag.rsplit("}", 1)[-1] != "svg":
                return False
            dimension_pattern = re.compile(
                r"\s*([+]?(?:\d+(?:\.\d*)?|\.\d+))(?:px|pt|pc|mm|cm|in|em|ex|rem|%)?\s*"
            )
            width = root.attrib.get("width")
            height = root.attrib.get("height")
            dimensions_valid = width is not None and height is not None
            if dimensions_valid:
                dimensions_valid = all(
                    (match := dimension_pattern.fullmatch(raw)) is not None
                    and float(match.group(1)) > 0
                    for raw in (width, height)
                )
            view_box = root.attrib.get("viewBox")
            view_box_valid = False
            if view_box is not None:
                values = [float(value) for value in re.split(r"[\s,]+", view_box.strip())]
                view_box_valid = len(values) == 4 and values[2] > 0 and values[3] > 0
            return dimensions_valid or view_box_valid
    except (OSError, ET.ParseError, ValueError, struct.error):
        return False
    return False


def _coerce(value: str) -> Any:
    stripped = value.strip()
    if stripped == "":
        return None
    try:
        return float(stripped)
    except ValueError:
        return stripped


def _load_records(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8", newline="") as handle:
            return [
                {key: _coerce(value) for key, value in row.items()}
                for row in csv.DictReader(handle)
            ]
    if path.suffix.lower() == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, list) or not all(isinstance(row, dict) for row in payload):
            raise ValueError("JSON de evidencia debe ser una lista de objetos")
        return payload
    if path.suffix.lower() == ".jsonl":
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        if not all(isinstance(row, dict) for row in rows):
            raise ValueError("JSONL de evidencia debe contener objetos")
        return rows
    raise ValueError("Las aserciones admiten fuentes CSV, JSON o JSONL")


def _filtered(records: list[dict[str, Any]], filters: dict[str, Any]) -> list[dict[str, Any]]:
    columns = {column for row in records for column in row}
    missing = set(filters) - columns
    if missing:
        raise ValueError(f"columnas de filtro inexistentes: {sorted(missing)}")
    return [
        row
        for row in records
        if all(row[column] == expected for column, expected in filters.items())
    ]


def _numeric(rows: list[dict[str, Any]], column: str) -> list[float]:
    values = [row.get(column) for row in rows]
    if not values or any(not isinstance(value, (int, float)) for value in values):
        raise ValueError(f"{column} no contiene valores numéricos en el scope solicitado")
    return [float(value) for value in values]


def _evaluate_assertion(root: Path, claim: dict[str, Any]) -> Any:
    source = claim.get("source")
    if not isinstance(source, str) or not source.startswith("data/"):
        raise ValueError("source debe ser una ruta bajo data/")
    source_path = (root / source).resolve()
    data_root = (root / "data").resolve()
    if data_root not in source_path.parents:
        raise ValueError("source debe permanecer dentro de data/")
    if not source_path.is_file():
        raise ValueError(f"fuente inexistente: {source}")
    records = _load_records(source_path)
    columns = {column for row in records for column in row}
    filters = claim.get("filters", {})
    if not isinstance(filters, dict):
        raise ValueError("filters debe ser un objeto")
    rows = _filtered(records, filters)
    operation = claim.get("operation")

    if operation == "row_count":
        return len(rows)
    if operation in {"sum", "min", "max", "mean"}:
        column = claim.get("column")
        if not isinstance(column, str):
            raise ValueError(f"{operation} requiere column")
        values = _numeric(rows, column)
        if operation == "sum":
            return sum(values)
        if operation == "min":
            return min(values)
        if operation == "max":
            return max(values)
        return sum(values) / len(values)
    if operation == "top":
        label_column = claim.get("label_column")
        value_column = claim.get("value_column")
        if not isinstance(label_column, str) or not isinstance(value_column, str):
            raise ValueError("top requiere label_column y value_column")
        missing = {label_column, value_column} - columns
        if missing:
            raise ValueError(f"columnas inexistentes: {sorted(missing)}")
        values = _numeric(rows, value_column)
        return rows[values.index(max(values))].get(label_column)
    if operation == "group_top":
        group_by = claim.get("group_by")
        label_column = claim.get("label_column")
        value_column = claim.get("value_column")
        if not all(isinstance(value, str) for value in (group_by, label_column, value_column)):
            raise ValueError("group_top requiere group_by, label_column y value_column")
        missing = {group_by, label_column, value_column} - columns
        if missing:
            raise ValueError(f"columnas inexistentes: {sorted(missing)}")
        groups: dict[Any, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            groups[row.get(group_by)].append(row)
        result: dict[str, Any] = {}
        for group, group_rows in groups.items():
            values = _numeric(group_rows, value_column)
            result[str(group)] = group_rows[values.index(max(values))].get(label_column)
        return result
    raise ValueError(f"operation no soportada: {operation!r}")


def _matches(actual: Any, expected: Any, tolerance: float) -> bool:
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            _matches(actual[key], expected[key], tolerance) for key in actual
        )
    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        return math.isclose(float(actual), float(expected), abs_tol=tolerance, rel_tol=0.0)
    return actual == expected


def _display_value(value: Any) -> Any:
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return value


def _normalize_visible(text: str) -> str:
    """Collapse whitespace and strip digit-group separators for comparison.

    The rendered value never carries thousands separators, but readable prose
    does ("1,736,236", "1.736.236", "1 736 236" vs "1736236"). Normalizing both
    sides lets the report keep natural formatting instead of being distorted to
    satisfy a literal match. A dot counts as a separator only before an exact
    three-digit group, so "0.5" stays a decimal.
    """
    collapsed = re.sub(r"(?<=\d)[\u00a0\u202f\u2009](?=\d)", "", text)
    collapsed = re.sub(r"\s+", " ", collapsed).strip()
    collapsed = re.sub(r"(?<=\d)\.(?=\d{3}(?!\d))", "", collapsed)
    collapsed = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", collapsed)
    # A remaining digit-comma-digit is a Spanish decimal comma ("12,5 %").
    return re.sub(r"(?<=\d),(?=\d)", ".", collapsed)


def _render_statement(template: str, actual: Any) -> str:
    if "{value" not in template:
        raise ValueError("statement debe incluir {value}")
    if "<" in template or ">" in template or "\n" in template:
        raise ValueError("statement debe ser texto visible de una sola línea")
    try:
        return template.format(value=_display_value(actual))
    except (KeyError, ValueError, AttributeError, IndexError) as exc:
        raise ValueError(f"statement inválido: {exc}") from exc


def _statement_matches(rendered: str, contexts: list[str]) -> bool:
    target = _normalize_visible(rendered)
    return any(_normalize_visible(context).endswith(target) for context in contexts)


def _validate_evidence(
    root: Path,
    scout_ids: list[str],
    report_ids: list[str],
    report_contexts: dict[str, list[str]],
    readings: list[list[str]],
) -> list[str]:
    errors: list[str] = []
    try:
        ledger = json.loads((root / "evidence.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"evidence.json inválido: {exc}"]
    if not isinstance(ledger, dict) or ledger.get("version") != 1:
        return ["evidence.json debe ser un objeto con version=1"]

    material_claims = ledger.get("material_claims")
    report_claims = ledger.get("report_claims")
    if not isinstance(material_claims, list) or not isinstance(report_claims, list):
        return ["evidence.json requiere listas material_claims y report_claims"]

    seen: set[str] = set()

    for claim in material_claims:
        if not isinstance(claim, dict) or not isinstance(claim.get("id"), str):
            errors.append("Cada material_claim requiere id")
            continue
        claim_id = claim["id"]
        if claim_id in seen:
            errors.append(f"Claim id duplicado: {claim_id}")
        seen.add(claim_id)
        if claim.get("resolution") != "Established":
            errors.append(f"Claim material no establecido: {claim_id}")
        provenance = claim.get("provenance")
        if provenance not in _ALLOWED_PROVENANCE:
            errors.append(f"Provenance inválida para claim material: {claim_id}")
        source = claim.get("source")
        if not isinstance(source, str) or not source.strip():
            errors.append(f"Claim material sin source: {claim_id}")
        if provenance == "Observed":
            if not claim.get("scope") or not claim.get("cutoff"):
                errors.append(f"Claim observado requiere scope y cutoff: {claim_id}")
        if scout_ids.count(claim_id) != 1:
            errors.append(f"SCOUT.md debe citar [claim:{claim_id}] exactamente una vez")

    for claim in report_claims:
        if not isinstance(claim, dict) or not isinstance(claim.get("id"), str):
            errors.append("Cada report_claim requiere id")
            continue
        claim_id = claim["id"]
        if claim_id in seen:
            errors.append(f"Claim id duplicado: {claim_id}")
        seen.add(claim_id)
        if report_ids.count(claim_id) != 1:
            errors.append(f"REPORT.md debe citar <!-- claim: {claim_id} --> exactamente una vez")
        try:
            tolerance = float(claim.get("tolerance", 0))
            actual = _evaluate_assertion(root, claim)
            expected = claim["expected"]
            if not _matches(actual, expected, tolerance):
                errors.append(
                    f"Claim {claim_id} no coincide: esperado={expected!r}, actual={actual!r}"
                )
            statement = claim.get("statement")
            if not isinstance(statement, str) or not statement.strip():
                errors.append(f"Claim {claim_id} requiere statement")
            else:
                contexts = report_contexts.get(claim_id, [])
                rendered = _render_statement(statement, actual)
                if not _statement_matches(rendered, contexts):
                    closest = max((c.strip() for c in contexts), key=len, default="")
                    detail = f"; el texto antes del marcador debe terminar con «{rendered}»"
                    if closest:
                        detail += f", pero encontré «…{closest[-80:]}»"
                    else:
                        detail += ", pero no hay texto visible antes del marcador"
                    errors.append(f"Texto visible no coincide con claim {claim_id}{detail}")
        except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError) as exc:
            errors.append(f"Claim {claim_id} inválido: {exc}")

    undeclared_report = sorted(set(report_ids) - seen)
    undeclared_scout = sorted(set(scout_ids) - seen)
    for claim_id in undeclared_report + undeclared_scout:
        errors.append(f"Marcador de claim no declarado: {claim_id}")

    if not readings:
        errors.append("REPORT.md requiere al menos una sección ### Reading o ### Lectura")
    for index, reading_claims in enumerate(readings, start=1):
        if not reading_claims:
            errors.append(f"Sección de lectura {index} sin claim declarativo")
    return errors


def validate_investigation(root: Path) -> list[str]:
    """Return every validation error for one investigation directory."""
    errors: list[str] = []
    if not root.is_dir():
        return [f"Directorio no encontrado: {root}"]

    for name in _REQUIRED_FILES:
        if not (root / name).is_file():
            errors.append(f"Falta {name}")
    if errors:
        return errors

    scout_signals = _markdown_signals((root / "SCOUT.md").read_text(encoding="utf-8"))
    query_index = (root / "QUERIES.md").read_text(encoding="utf-8")
    report_signals = _markdown_signals((root / "REPORT.md").read_text(encoding="utf-8"))
    query_files = sorted(root.glob("query_[0-9][0-9]_*.sql"))
    if not query_files:
        errors.append("No hay queries analíticas query_NN_<purpose>.sql")

    report_links = set(report_signals["links"])
    image_links = set(report_signals["images"])
    for query_file in query_files:
        name = query_file.name
        if query_index.count(name) != 1:
            errors.append(f"{name} debe aparecer exactamente una vez en QUERIES.md")
        if name not in report_links:
            errors.append(f"{name} debe estar enlazada en REPORT.md")

    indexed_queries = set(_QUERY_PATTERN.findall(query_index))
    existing_queries = {path.name for path in query_files}
    for missing in sorted(indexed_queries - existing_queries):
        errors.append(f"QUERIES.md referencia un SQL inexistente: {missing}")

    for raw_target in report_links | image_links:
        target = _local_target(root, raw_target)
        if target is not None and not target.is_file():
            errors.append(f"REPORT.md contiene un enlace local inexistente: {raw_target}")

    figures_dir = root / "figures"
    figures = [] if not figures_dir.is_dir() else [
        path for path in figures_dir.iterdir() if path.suffix.lower() in _IMAGE_SUFFIXES
    ]
    for figure in sorted(figures):
        relative = figure.relative_to(root).as_posix()
        if relative not in image_links:
            errors.append(f"Figura no embebida en REPORT.md: {relative}")
        if not _valid_image(figure):
            errors.append(f"Figura inválida: {relative}")

    root_results = [path for path in root.iterdir() if path.suffix.lower() in _RESULT_SUFFIXES]
    root_results = [path for path in root_results if path.name != "evidence.json"]
    for result in sorted(root_results):
        errors.append(f"Resultado persistido fuera de data/: {result.name}")

    data_dir = root / "data"
    persisted_results = [] if not data_dir.is_dir() else [
        path for path in data_dir.rglob("*") if path.is_file() and path.suffix.lower() in _RESULT_SUFFIXES
    ]
    for result in persisted_results:
        relative = result.relative_to(root).as_posix()
        if relative not in query_index:
            errors.append(f"Resultado no registrado en QUERIES.md: {relative}")

    errors.extend(
        _validate_evidence(
            root,
            scout_signals["scout_claims"],
            report_signals["report_claims"],
            report_signals["report_claim_contexts"],
            report_signals["readings"],
        )
    )
    return errors


def questions_without_figure(report_text: str) -> list[str]:
    """Return the titles of report questions that have a reading but no embedded figure.

    A question is a top-level (``#`` or ``##``) section containing a ``### Reading``
    or ``### Lectura``. This is advisory: a one-number answer may need no figure,
    so the result is printed as a warning and never fails validation.
    """
    sections: list[dict[str, Any]] = []
    pending_heading: int | None = None
    for token in _MARKDOWN.parse(report_text):
        if token.type == "heading_open":
            pending_heading = int(token.tag[1:])
            continue
        if token.type != "inline":
            continue
        if pending_heading is not None:
            level, pending_heading = pending_heading, None
            title = token.content.strip()
            if level <= 2:
                sections.append({"title": title, "reading": False, "image": False})
            elif level == 3 and title.casefold() in {"reading", "lectura"} and sections:
                sections[-1]["reading"] = True
            continue
        if sections and any(child.type == "image" for child in token.children or []):
            sections[-1]["image"] = True
    return [s["title"] for s in sections if s["reading"] and not s["image"]]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Valida artefactos de una investigación de datos.")
    parser.add_argument("output_dir", type=Path)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    root = args.output_dir.expanduser().resolve()
    errors = validate_investigation(root)
    report = root / "REPORT.md"
    if report.is_file():
        for title in questions_without_figure(report.read_text(encoding="utf-8")):
            print(
                f"AVISO: «{title}» no tiene figura embebida; si el resultado tiene forma "
                "(tendencia, ranking, distribución, comparación entre grupos), graficalo.",
                file=sys.stderr,
            )
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("Investigación válida")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
