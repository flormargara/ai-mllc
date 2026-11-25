from __future__ import annotations

import base64
import json
import struct
import zlib
from pathlib import Path

import validate_investigation

_VALID_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def _ledger(expected: float = 1) -> dict:
    return {
        "version": 1,
        "material_claims": [
            {
                "id": "orders-source",
                "provenance": "Confirmed",
                "resolution": "Established",
                "source": "caller",
            }
        ],
        "report_claims": [
            {
                "id": "orders-total",
                "source": "data/orders.csv",
                "operation": "sum",
                "column": "n",
                "expected": expected,
                "statement": "Total: {value}.",
            }
        ],
    }


def _write_valid_investigation(root: Path) -> None:
    (root / "data").mkdir(parents=True)
    (root / "figures").mkdir()
    (root / "SCOUT.md").write_text(
        "# Scout\n[claim:orders-source] Orders source confirmed by caller.\n",
        encoding="utf-8",
    )
    (root / "query_01_orders.sql").write_text("SELECT 1\n", encoding="utf-8")
    (root / "data" / "orders.csv").write_text("n\n1\n", encoding="utf-8")
    (root / "figures" / "orders.png").write_bytes(_VALID_PNG)
    (root / "QUERIES.md").write_text(
        "| File | Result |\n|---|---|\n"
        "| `query_01_orders.sql` | `data/orders.csv` |\n",
        encoding="utf-8",
    )
    (root / "REPORT.md").write_text(
        "# Report\n"
        "[Query](query_01_orders.sql)\n"
        "![Orders](figures/orders.png)\n"
        "### Reading\n"
        "Total: 1. <!-- claim: orders-total -->\n",
        encoding="utf-8",
    )
    (root / "evidence.json").write_text(
        json.dumps(_ledger()), encoding="utf-8"
    )


def test_valid_investigation_passes(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)

    assert validate_investigation.validate_investigation(tmp_path) == []


def test_figure_mention_is_not_an_embed(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "REPORT.md").write_text(
        "# Report\n"
        "[Query](query_01_orders.sql)\n"
        "Figure: `figures/orders.png`\n"
        "### Reading\n"
        "Total: 1. <!-- claim: orders-total -->\n",
        encoding="utf-8",
    )

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "Figura no embebida en REPORT.md: figures/orders.png" in errors


def test_corrupt_png_is_rejected(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "figures" / "orders.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "Figura inválida: figures/orders.png" in errors


def test_persisted_results_must_live_under_data(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "result.csv").write_text("n\n1\n", encoding="utf-8")

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "Resultado persistido fuera de data/: result.csv" in errors


def test_material_hypothesis_blocks_completion(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    ledger = _ledger()
    ledger["material_claims"][0]["resolution"] = "Hypothesis"
    (tmp_path / "evidence.json").write_text(json.dumps(ledger), encoding="utf-8")

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "Claim material no establecido: orders-source" in errors


def test_wrong_report_claim_blocks_completion(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "evidence.json").write_text(
        json.dumps(_ledger(expected=2)), encoding="utf-8"
    )

    errors = validate_investigation.validate_investigation(tmp_path)

    assert any("orders-total no coincide" in error for error in errors)


def test_empty_ledger_does_not_cover_claim_markers(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "evidence.json").write_text(
        json.dumps({"version": 1, "material_claims": [], "report_claims": []}),
        encoding="utf-8",
    )

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "Marcador de claim no declarado: orders-source" in errors
    assert "Marcador de claim no declarado: orders-total" in errors


def test_group_top_assertion_checks_every_group(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "data" / "orders.csv").write_text(
        "age,category,n\n18-25,A,10\n18-25,B,4\n66+,A,2\n66+,B,8\n",
        encoding="utf-8",
    )
    ledger = _ledger()
    ledger["report_claims"][0] = {
        "id": "orders-total",
        "source": "data/orders.csv",
        "operation": "group_top",
        "group_by": "age",
        "label_column": "category",
        "value_column": "n",
        "expected": {"18-25": "A", "66+": "B"},
        "statement": "Leaders: {value}.",
    }
    (tmp_path / "REPORT.md").write_text(
        (tmp_path / "REPORT.md")
        .read_text(encoding="utf-8")
        .replace("Total: 1.", 'Leaders: {"18-25":"A","66+":"B"}.'),
        encoding="utf-8",
    )
    (tmp_path / "evidence.json").write_text(json.dumps(ledger), encoding="utf-8")

    assert validate_investigation.validate_investigation(tmp_path) == []



def test_markdown_inside_code_does_not_satisfy_links_or_claims(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "REPORT.md").write_text(
        "# Report\n"
        "```markdown\n"
        "[Query](query_01_orders.sql)\n"
        "![Orders](figures/orders.png)\n"
        "### Reading\n"
        "Total: 1. <!-- claim: orders-total -->\n"
        "```\n",
        encoding="utf-8",
    )

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "query_01_orders.sql debe estar enlazada en REPORT.md" in errors
    assert "Figura no embebida en REPORT.md: figures/orders.png" in errors
    assert "REPORT.md requiere al menos una sección ### Reading o ### Lectura" in errors


def test_material_claim_requires_source(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    ledger = _ledger()
    del ledger["material_claims"][0]["source"]
    (tmp_path / "evidence.json").write_text(json.dumps(ledger), encoding="utf-8")

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "Claim material sin source: orders-source" in errors


def test_missing_filter_column_is_not_treated_as_null(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    ledger = _ledger()
    ledger["report_claims"][0]["filters"] = {"missing": None}
    (tmp_path / "evidence.json").write_text(json.dumps(ledger), encoding="utf-8")

    errors = validate_investigation.validate_investigation(tmp_path)

    assert any("columnas de filtro inexistentes" in error for error in errors)


def test_negative_svg_dimensions_are_rejected(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "figures" / "bad.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="-1" height="10"></svg>',
        encoding="utf-8",
    )
    report = (tmp_path / "REPORT.md").read_text(encoding="utf-8")
    (tmp_path / "REPORT.md").write_text(
        report.replace("### Reading", "![Bad](figures/bad.svg)\n### Reading"),
        encoding="utf-8",
    )

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "Figura inválida: figures/bad.svg" in errors



def test_invalid_png_bit_depth_is_rejected(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    invalid = bytearray(_VALID_PNG)
    assert invalid[12:16] == b"IHDR"
    invalid[24] = 3
    invalid[29:33] = struct.pack(">I", zlib.crc32(invalid[12:29]) & 0xFFFFFFFF)
    (tmp_path / "figures" / "orders.png").write_bytes(invalid)

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "Figura inválida: figures/orders.png" in errors



def test_double_backtick_claim_marker_is_not_evidence(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    report = (tmp_path / "REPORT.md").read_text(encoding="utf-8")
    report = report.replace(
        "<!-- claim: orders-total -->", "``<!-- claim: orders-total -->``"
    )
    (tmp_path / "REPORT.md").write_text(report, encoding="utf-8")

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "REPORT.md debe citar <!-- claim: orders-total --> exactamente una vez" in errors
    assert "Sección de lectura 1 sin claim declarativo" in errors


def test_blockquoted_fence_does_not_create_links(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "REPORT.md").write_text(
        "# Report\n"
        "> ```markdown\n"
        "> [Query](query_01_orders.sql)\n"
        "> ![Orders](figures/orders.png)\n"
        "> ```\n"
        "### Reading\n"
        "Total: 1. <!-- claim: orders-total -->\n",
        encoding="utf-8",
    )

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "query_01_orders.sql debe estar enlazada en REPORT.md" in errors
    assert "Figura no embebida en REPORT.md: figures/orders.png" in errors


def test_svg_requires_dimensions_or_viewbox(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "figures" / "bad.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"></svg>', encoding="utf-8"
    )
    report = (tmp_path / "REPORT.md").read_text(encoding="utf-8")
    (tmp_path / "REPORT.md").write_text(
        report.replace("### Reading", "![Bad](figures/bad.svg)\n### Reading"),
        encoding="utf-8",
    )

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "Figura inválida: figures/bad.svg" in errors


def test_svg_rejects_unknown_dimension_units(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "figures" / "bad.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="10garbage" height="10"></svg>',
        encoding="utf-8",
    )
    report = (tmp_path / "REPORT.md").read_text(encoding="utf-8")
    (tmp_path / "REPORT.md").write_text(
        report.replace("### Reading", "![Bad](figures/bad.svg)\n### Reading"),
        encoding="utf-8",
    )

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "Figura inválida: figures/bad.svg" in errors


def test_observed_material_claim_requires_scope_and_cutoff(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    ledger = _ledger()
    ledger["material_claims"][0]["provenance"] = "Observed"
    (tmp_path / "evidence.json").write_text(json.dumps(ledger), encoding="utf-8")

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "Claim observado requiere scope y cutoff: orders-source" in errors


def test_each_reading_requires_a_claim(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    report = (tmp_path / "REPORT.md").read_text(encoding="utf-8")
    (tmp_path / "REPORT.md").write_text(
        report + "\n### Lectura\nOtra conclusión sin evidencia.\n", encoding="utf-8"
    )

    errors = validate_investigation.validate_investigation(tmp_path)

    assert "Sección de lectura 2 sin claim declarativo" in errors


def test_validator_never_executes_investigation_python(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    marker = tmp_path / "executed"
    (tmp_path / "analysis.py").write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('bad')\n",
        encoding="utf-8",
    )

    assert validate_investigation.validate_investigation(tmp_path) == []
    assert not marker.exists()



def test_visible_report_value_must_match_recomputed_claim(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    report = (tmp_path / "REPORT.md").read_text(encoding="utf-8")
    (tmp_path / "REPORT.md").write_text(
        report.replace("Total: 1.", "Total: 999."), encoding="utf-8"
    )

    errors = validate_investigation.validate_investigation(tmp_path)

    assert any(
        "Texto visible no coincide con claim orders-total" in error for error in errors
    )



def test_thousands_separators_in_prose_still_match(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "data" / "orders.csv").write_text(
        "n\n" + "\n".join("1000" for _ in range(1736)) + "\n", encoding="utf-8"
    )
    ledger = _ledger(expected=1736000)
    (tmp_path / "evidence.json").write_text(json.dumps(ledger), encoding="utf-8")
    report = (tmp_path / "REPORT.md").read_text(encoding="utf-8")
    (tmp_path / "REPORT.md").write_text(
        report.replace("Total: 1.", "Total: 1,736,000."), encoding="utf-8"
    )

    assert validate_investigation.validate_investigation(tmp_path) == []


def test_claim_marker_alone_on_its_line_uses_preceding_paragraph(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    ledger = _ledger()
    ledger["report_claims"][0]["statement"] = "El total observado fue {value}."
    (tmp_path / "evidence.json").write_text(json.dumps(ledger), encoding="utf-8")
    (tmp_path / "REPORT.md").write_text(
        "# Report\n"
        "[Query](query_01_orders.sql)\n"
        "![Orders](figures/orders.png)\n"
        "### Reading\n"
        "El total observado fue 1.\n"
        "<!-- claim: orders-total -->\n",
        encoding="utf-8",
    )

    assert validate_investigation.validate_investigation(tmp_path) == []


def test_visible_mismatch_error_names_expected_and_actual(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    report = (tmp_path / "REPORT.md").read_text(encoding="utf-8")
    (tmp_path / "REPORT.md").write_text(
        report.replace("Total: 1.", "Total: 999."), encoding="utf-8"
    )

    errors = validate_investigation.validate_investigation(tmp_path)

    mismatch = next(
        error for error in errors if "no coincide con claim orders-total" in error
    )
    assert "Total: 1." in mismatch
    assert "999" in mismatch



def test_hidden_html_comment_cannot_be_a_visible_statement(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    ledger = _ledger()
    ledger["report_claims"][0]["statement"] = "<!-- {value} -->"
    (tmp_path / "evidence.json").write_text(json.dumps(ledger), encoding="utf-8")
    report = (tmp_path / "REPORT.md").read_text(encoding="utf-8")
    (tmp_path / "REPORT.md").write_text(
        report.replace("Total: 1.", "<!-- 1 -->"), encoding="utf-8"
    )

    errors = validate_investigation.validate_investigation(tmp_path)

    assert any("texto visible" in error.lower() for error in errors)


def test_spanish_dot_thousands_in_natural_prose_match(tmp_path: Path) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "data" / "orders.csv").write_text("n\n26877\n", encoding="utf-8")
    ledger = _ledger(expected=26877)
    ledger["report_claims"][0]["statement"] = "{value} también aparecen en la fact"
    (tmp_path / "evidence.json").write_text(json.dumps(ledger), encoding="utf-8")
    (tmp_path / "REPORT.md").write_text(
        "# Report\n"
        "[Query](query_01_orders.sql)\n"
        "![Orders](figures/orders.png)\n"
        "### Lectura\n"
        "La barra más alta responde: de las personas con salario, 26.877 también aparecen "
        "en la fact <!-- claim: orders-total -->, así que casi todas coinciden.\n",
        encoding="utf-8",
    )

    assert validate_investigation.validate_investigation(tmp_path) == []


def test_decimal_dot_is_not_a_thousands_separator() -> None:
    assert validate_investigation._normalize_visible("0.5 y 1.736.236") == "0.5 y 1736236"


def test_spanish_decimal_comma_matches_rendered_dot() -> None:
    assert validate_investigation._normalize_visible("12,5 % de 1,736,236") == "12.5 % de 1736236"


def test_questions_without_figure_are_listed() -> None:
    report = (
        "# Informe\n"
        "## Pregunta 1: con figura\n"
        "![Tendencia](figures/t.png)\n"
        "### Lectura\n"
        "Texto.\n"
        "## Pregunta 2: solo tabla\n"
        "| a | b |\n|---|---|\n| 1 | 2 |\n"
        "### Lectura\n"
        "Texto.\n"
    )

    assert validate_investigation.questions_without_figure(report) == ["Pregunta 2: solo tabla"]


def test_missing_figure_warns_but_does_not_fail(tmp_path: Path, capsys, monkeypatch) -> None:
    _write_valid_investigation(tmp_path)
    (tmp_path / "figures" / "orders.png").unlink()
    (tmp_path / "REPORT.md").write_text(
        "# Report\n"
        "[Query](query_01_orders.sql)\n"
        "### Reading\n"
        "Total: 1. <!-- claim: orders-total -->\n",
        encoding="utf-8",
    )
    monkeypatch.setattr("sys.argv", ["validate_investigation.py", str(tmp_path)])

    assert validate_investigation.main() == 0
    assert "AVISO" in capsys.readouterr().err
