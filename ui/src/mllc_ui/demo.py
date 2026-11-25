"""A demo project built only with the real core operations.

``build_demo_project`` writes an initiative that walks several stages into a
directory of the caller's choosing, leaving every state the tracking panel
has to show. It never reads or writes a ``.mllc/`` outside that directory.
"""

from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path
from typing import Any

from mllc_core.golden_rules import GoldenRuleCatalog
from mllc_core.operations import Core

from mllc_ui.artifact_paths import ARTIFACTS_DIR

_DS = "data_scientist"


def _catalog() -> GoldenRuleCatalog:
    """A tiny golden-rule catalog: one blocking rule and one alert."""
    return GoldenRuleCatalog.from_dicts(
        [
            {
                "id": "features-as-of-sin-leakage",
                "version": 1,
                "default_force": "bloqueante",
                "mechanism": "check_determinista",
                "applicability": {"stage": "features", "capability": "harvest-features"},
                "status": "active",
            },
            {
                "id": "asociacion-anomala-dispara-probe",
                "version": 1,
                "default_force": "alerta",
                "mechanism": "check_determinista",
                "applicability": {"stage": "features", "capability": "harvest-features"},
                "status": "active",
            },
        ]
    )


def _sample_csv(rows: int = 1500) -> str:
    """A table longer than the preview the panel shows of a csv."""
    lines = ["cliente_id,antiguedad_dias,facturas_impagas,target"]
    for n in range(1, rows + 1):
        lines.append(f"{10_000 + n},{30 + (n * 7) % 900},{n % 4},{1 if n % 9 == 0 else 0}")
    return "\n".join(lines) + "\n"


_REPORT_HTML = """<!doctype html>
<html lang="es"><head><meta charset="utf-8"><title>Reporte de validación</title>
<style>body{font-family:sans-serif;margin:1rem}td,th{border:1px solid #ccc;padding:.3rem .6rem}</style>
</head><body>
<h1>Reporte de validación</h1>
<p>Corte temporal: últimos dos meses.</p>
<table><tr><th>Modelo</th><th>AUC</th></tr>
<tr><td>Regresión logística</td><td>0,74</td></tr>
<tr><td>Gradient boosting</td><td>0,81</td></tr></table>
<p id="nota">Reporte estático.</p>
<script>document.getElementById("nota").textContent = "Reporte generado con un script aislado.";</script>
</body></html>
"""


def _write_artifact(root: Path, rel: str, content: bytes) -> str:
    """Write an artifact under the project root; return its root-relative path."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return rel


def _write_text(root: Path, rel: str, text: str) -> str:
    return _write_artifact(root, rel, text.encode("utf-8"))


def _png_chunk(kind: bytes, body: bytes) -> bytes:
    return (
        struct.pack(">I", len(body))
        + kind
        + body
        + struct.pack(">I", zlib.crc32(kind + body))
    )


def _bar_chart_png(heights: tuple[int, ...], *, bar: int = 24, gap: int = 8, size: int = 96) -> bytes:
    """A small RGB bar chart encoded as a PNG with the standard library only."""
    width = len(heights) * (bar + gap) + gap
    background, fill = (245, 245, 245), (52, 101, 164)
    rows = bytearray()
    for y in range(size):
        rows.append(0)  # filter type: none
        for x in range(width):
            index, offset = divmod(x - gap, bar + gap)
            in_bar = 0 <= x - gap and offset < bar and index < len(heights)
            rows.extend(fill if in_bar and y >= size - heights[index] else background)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, size, 8, 2, 0, 0, 0))
        + _png_chunk(b"IDAT", zlib.compress(bytes(rows)))
        + _png_chunk(b"IEND", b"")
    )


def _write_png(root: Path, rel: str, heights: tuple[int, ...]) -> str:
    return _write_artifact(root, rel, _bar_chart_png(heights))


def _notebook(cells: list[tuple[str, str]]) -> str:
    """A minimal nbformat 4 notebook from ``(cell_type, source)`` pairs."""
    built: list[dict[str, Any]] = []
    for cell_type, source in cells:
        cell: dict[str, Any] = {"cell_type": cell_type, "metadata": {}, "source": source.splitlines(True)}
        if cell_type == "code":
            cell.update(execution_count=None, outputs=[])
        built.append(cell)
    return json.dumps(
        {"nbformat": 4, "nbformat_minor": 5, "metadata": {}, "cells": built},
        ensure_ascii=False,
        indent=1,
    )


def _ref(location: str, description: str, skill: str, role: str | None = None) -> dict[str, Any]:
    """An artifact reference as an agent declares it."""
    ref = {"location": location, "description": description, "skill": skill}
    if role is not None:
        ref["role"] = role
    return ref


class _Session:
    """Thin helper that threads ``expected_last_seq`` through core calls."""

    def __init__(self, core: Core) -> None:
        self.core = core

    def result(self, stage: str, content: dict[str, Any], **kwargs: Any) -> str:
        out = self.core.record_result(
            stage=stage,
            content=content,
            expected_last_seq=self.core.journal.last_seq(),
            **kwargs,
        )
        return out["result_id"]

    def evaluate(
        self,
        result_id: str,
        rule_id: str,
        outcome: str,
        evidence: str,
        applicability: dict[str, Any],
    ) -> None:
        self.core.evaluate_golden_rule(
            result_id=result_id,
            rule_id=rule_id,
            rule_version=1,
            mechanism="check_determinista",
            outcome=outcome,
            applicability=applicability,
            evidence=evidence,
            expected_last_seq=self.core.journal.last_seq(),
        )

    def decide(self, result_id: str, decision: str, rationale: str | None = None) -> None:
        self.core.decide(
            result_id=result_id,
            decision=decision,
            decided_by=_DS,
            rationale=rationale,
            expected_last_seq=self.core.journal.last_seq(),
        )


def build_demo_project(destination: Path | str) -> Path:
    """Build the demo project inside ``destination`` and return its root.

    The root is the directory that contains ``.mllc/``. Raises
    ``FileExistsError`` when ``destination`` already has a ``.mllc/``, so an
    existing project's journal is never appended to.
    """
    root = Path(destination)
    if (root / ".mllc").exists():
        raise FileExistsError(f"{root / '.mllc'} already exists; refusing to build the demo over it")
    root.mkdir(parents=True, exist_ok=True)
    core = Core(root / ".mllc", catalog=_catalog())
    core.initialize()
    s = _Session(core)

    art = ARTIFACTS_DIR
    brief = _write_text(
        root,
        f"{art}/intake/brief.md",
        "# Brief: churn del plan mensual\n\n"
        "**Objetivo:** anticipar qué clientes del plan mensual cancelarán en los próximos 30 días.\n\n"
        "## Decisión de negocio\n\n"
        "- Priorizar llamadas de retención del equipo comercial.\n"
        "- Capacidad: 2.000 llamadas por semana.\n",
    )
    intake = s.result(
        "intake",
        {
            "conclusion": "Predecir la baja de clientes del plan mensual en los próximos 30 días.",
            "assumptions": ["Una baja es una cancelación efectiva, no una pausa."],
        },
        artifact_refs=(_ref(brief, "Brief del proyecto", "frame-initiative", "brief"),),
    )
    s.decide(intake, "aceptar", "El alcance y el objetivo de negocio quedaron acordados con el área comercial.")

    fuentes = _write_text(
        root,
        f"{art}/understand/fuentes.md",
        "# Fuentes candidatas\n\n"
        "| Fuente | Grano | Uso |\n|---|---|---|\n"
        "| suscripciones | cliente-mes | target y antigüedad |\n"
        "| facturación | factura | montos y mora |\n"
        "| soporte | ticket | contactos previos |\n",
    )
    _write_text(
        root,
        f"{art}/understand/glosario.md",
        "# Glosario\n\n- **Baja:** cancelación efectiva del plan.\n- **Reactivado:** cliente que vuelve dentro de 60 días.\n",
    )
    understand = s.result(
        "understand",
        {
            "conclusion": "La fuente de suscripciones puede sostener el target sin revelarlo.",
            "limitations": ["Las bajas de 2022 no tienen motivo registrado."],
        },
        depends_on=(intake,),
        artifact_refs=(_ref(fuentes, "Fuentes de datos", "athena-lake-explorer"),),
    )
    s.decide(understand, "aceptar")

    _write_text(
        root,
        f"{art}/observe/universo.md",
        "# Universo de observación\n\n"
        "Clientes activos al corte con al menos 30 días de antigüedad.\n\n"
        "Validación: holdout temporal con los dos últimos meses.\n\n"
        "## Filtro del universo\n\n"
        "```sql\n"
        "select cliente_id\nfrom suscripciones\n"
        "where estado = 'activo'\n  and antiguedad_dias >= 30;\n"
        "```\n\n"
        "- Corte mensual, el último día del mes.\n"
        "- Sin clientes de prueba.\n",
    )
    observe = s.result(
        "observe",
        {
            "conclusion": "Universo: clientes activos al corte; ventana de observación de 90 días.",
            "unknowns": ["Falta confirmar el tratamiento de clientes reactivados."],
        },
        depends_on=(understand,),
    )
    s.decide(
        observe,
        "aceptar-condicionalmente",
        "Se acepta con la condición de resolver los reactivados antes de construir el dataset.",
    )

    importancia = _write_png(root, f"{art}/features/importancia.png", (72, 55, 41, 30, 18))
    features = s.result(
        "features",
        {
            "conclusion": "Se construyeron 24 features de uso, facturación y soporte, todas as-of el corte.",
            "evidence": "Importancia por permutación sobre un modelo de referencia.",
        },
        depends_on=(observe,),
        artifact_refs=(
            _ref(importancia, "Importancia de las features", "athena-feature-engineer", "evidencia"),
            _ref(f"{art}/features/correlaciones.md", "Correlaciones con el target", "notebook-report"),
        ),
    )
    s.decide(features, "aceptar")
    # Written after the result was recorded: no result references it.
    _write_text(
        root,
        f"{art}/features/auditoria/notas.md",
        "# Notas de auditoría\n\nRevisar las features derivadas de facturación contra el corte.\n",
    )

    resumen_v1 = _write_text(
        root,
        f"{art}/dataset/resumen_v1.md",
        "# Dataset v1\n\n180 mil clientes, 11 % de bajas. Incluye reactivados como activos.\n",
    )
    dataset_v1 = s.result(
        "dataset",
        {
            "conclusion": "Dataset de entrenamiento con 180 mil clientes y 11 % de bajas.",
            "limitations": ["Los reactivados se incluyen como clientes activos."],
        },
        depends_on=(features,),
        artifact_refs=(_ref(resumen_v1, "Resumen del dataset v1", "modeling-dataset-builder"),),
    )
    s.decide(dataset_v1, "aceptar")

    experimentos = _write_text(
        root,
        f"{art}/model/experimentos.ipynb",
        _notebook(
            [
                ("markdown", "# Experimentos\n\nComparación de candidatos sobre validación temporal."),
                ("code", "auc = {'logistica': 0.74, 'gradient_boosting': 0.81}\nauc"),
            ]
        ),
    )
    _write_text(
        root,
        f"{art}/model/comparacion.md",
        "# Comparación de candidatos\n\n- Regresión logística: AUC 0,74\n- Gradient boosting: AUC 0,81\n",
    )
    _write_png(root, f"{art}/model/curva_roc.png", (20, 44, 63, 78, 88, 93))
    _write_text(root, f"{art}/model/reporte.html", _REPORT_HTML)
    model_v1 = s.result(
        "model",
        {
            "conclusion": "Gradient boosting con AUC de 0,81 en validación temporal.",
            "recommendation": "Usar el umbral que captura el 30 % de las bajas con mayor riesgo.",
        },
        depends_on=(dataset_v1,),
        artifact_refs=(_ref(experimentos, "Notebook de experimentos", "ml-modeling-lab"),),
    )
    s.decide(model_v1, "seleccionar", "Supera al baseline de regresión logística en todos los cortes.")

    plan = _write_text(
        root,
        f"{art}/deploy/plan.md",
        "# Plan de despliegue\n\n1. Scoring semanal en lote.\n2. Monitoreo de drift y performance.\n3. Camino de rollback al modelo anterior.\n",
    )
    deploy = s.result(
        "deploy",
        {
            "conclusion": "Plan de despliegue: scoring semanal en lote y monitoreo de drift.",
            "limitations": ["El despliegue real todavía no ocurrió en producción."],
        },
        artifact_refs=(_ref(plan, "Plan de despliegue", "sagemaker-mlops-pipeline"),),
    )
    s.decide(deploy, "aceptar")

    # The reactivated customers were resolved: a new dataset supersedes the
    # first one, and the model that was built on it needs review.
    resumen_v2 = _write_text(
        root,
        f"{art}/dataset/resumen_v2.md",
        "# Dataset v2\n\n171 mil clientes, 12 % de bajas. Sin reactivados.\n",
    )
    consulta = _write_text(
        root,
        f"{art}/dataset/consulta_entrenamiento.sql",
        "-- Universo de entrenamiento: clientes activos al corte, sin reactivados.\n"
        "SELECT c.cliente_id,\n"
        "       c.antiguedad_dias,\n"
        "       c.facturas_impagas,\n"
        "       b.dio_de_baja AS target\n"
        "FROM suscripciones AS c\n"
        "LEFT JOIN bajas_30d AS b USING (cliente_id)\n"
        "WHERE c.estado = 'activo'\n"
        "  AND c.antiguedad_dias >= 30\n"
        "  AND c.reactivado = FALSE;\n",
    )
    _write_text(root, f"{art}/dataset/muestra.csv", _sample_csv())
    dataset_v2 = s.result(
        "dataset",
        {"conclusion": "Dataset corregido: los reactivados se excluyen del universo."},
        depends_on=(features,),
        artifact_refs=(
            _ref(resumen_v2, "Resumen del dataset v2", "modeling-dataset-builder"),
            _ref(consulta, "Consulta del dataset", "modeling-dataset-builder", "sql"),
        ),
    )
    s.decide(dataset_v2, "aceptar", "Se excluyen los reactivados, como pedía la condición de observe.")

    # A late audit finds a reference to the future in one feature.
    s.evaluate(
        features,
        "features-as-of-sin-leakage",
        "no_cumple",
        "La feature dias_desde_ultima_factura usa la factura posterior al corte.",
        {"stage": "features"},
    )
    s.evaluate(
        features,
        "asociacion-anomala-dispara-probe",
        "no_cumple",
        "La asociación de dias_desde_ultima_factura con la baja es anormalmente alta.",
        {"stage": "features"},
    )
    return root
