#!/usr/bin/env python3
"""Build a self-contained feature audit report from persisted local artifacts.

This script never queries a data source. It consumes a report manifest, a bounded aligned
feature dataset, and full-population health metrics produced by the caller.

A manifest without `target` (or with `target: null`) runs the target-free audit:
health, distributions and feature-feature redundancy, with no analysis that reads
the target. A manifest with a target adds feature-target leakage alerts and
target-split distributions.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import math
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pandas.api.types import is_numeric_dtype

STATUS_LABELS = {
    "CONSTRUIDA": "✅ CONSTRUIDA",
    "REUTILIZADA": "♻️ REUTILIZADA",
    "NO FABRICABLE": "❌ NO FABRICABLE",
    "HANDOFF INCOMPLETO": "⛔ HANDOFF INCOMPLETO",
}
REQUIRED_HEALTH_COLUMNS = {
    "feature",
    "universe_rows",
    "output_rows",
    "null_count",
    "inf_count",
    "denominator_zero_count",
    "out_of_range_count",
    "distinct_count",
    "duplicate_grain_rows",
}
HEALTH_COUNT_COLUMNS = sorted(REQUIRED_HEALTH_COLUMNS - {"feature"})
VALID_STATUSES = set(STATUS_LABELS)
EXECUTED_STATUSES = {"CONSTRUIDA", "REUTILIZADA"}
NULL_REJECT_THRESHOLD = 0.80
ASSOCIATION_SUSPICIOUS_THRESHOLD = 0.60
ASSOCIATION_STRONG_THRESHOLD = 0.80
DEFAULT_MAX_SAMPLE_ROWS = 150_000
DEFAULT_SAMPLE_SEED = 1729
SAMPLE_STRATEGY = "deterministic hash over grain"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a reproducible HTML audit for constructed features."
    )
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--health", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    return parser.parse_args()


def load_table(path: Path) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix in {".parquet", ".pq"}:
        return pd.read_parquet(path)
    if suffix == ".csv":
        return pd.read_csv(path)
    raise ValueError(f"Unsupported data format: {path}. Use Parquet or CSV.")


def validate_manifest(manifest: dict[str, Any]) -> None:
    required = {"title", "grain_columns", "features"}
    missing = required - manifest.keys()
    if missing:
        raise ValueError(f"Manifest missing keys: {sorted(missing)}")

    grain_columns = manifest["grain_columns"]
    if not isinstance(grain_columns, list) or not grain_columns or not all(
        isinstance(column, str) and column for column in grain_columns
    ):
        raise ValueError("manifest.grain_columns must be a non-empty list of column names")

    target = manifest.get("target")
    if target is None:
        pass
    elif not isinstance(target, dict) or not target.get("column"):
        raise ValueError("manifest.target.column is required")
    elif target.get("type") not in {"classification", "regression"}:
        raise ValueError("manifest.target.type must be classification or regression")

    features = manifest["features"]
    if not isinstance(features, list) or not features:
        raise ValueError("manifest.features must contain the handoff inventory")
    feature_names = [item.get("name") for item in features]
    if any(not name for name in feature_names):
        raise ValueError("Every manifest feature requires a name")
    if len(feature_names) != len(set(feature_names)):
        raise ValueError("Manifest feature names must be unique")
    invalid_statuses = sorted(
        {item.get("status") for item in features if item.get("status") not in VALID_STATUSES},
        key=str,
    )
    if invalid_statuses:
        raise ValueError(f"Unknown manifest feature statuses: {invalid_statuses}")


def validate_health(health: pd.DataFrame, manifest: dict[str, Any]) -> None:
    missing = REQUIRED_HEALTH_COLUMNS - set(health.columns)
    if missing:
        raise ValueError(f"Health metrics missing columns: {sorted(missing)}")
    if health["feature"].duplicated().any():
        duplicates = health.loc[health["feature"].duplicated(), "feature"].tolist()
        raise ValueError(f"Health metrics contain duplicate features: {duplicates}")

    manifest_names = {item["name"] for item in manifest["features"]}
    health_names = set(health["feature"].dropna())
    if manifest_names != health_names:
        missing_health = sorted(manifest_names - health_names)
        extra_health = sorted(health_names - manifest_names)
        raise ValueError(
            f"Health inventory mismatch; missing={missing_health}, extra={extra_health}"
        )

    status_by_name = {item["name"]: item["status"] for item in manifest["features"]}
    for _, row in health.iterrows():
        feature = row["feature"]
        raw_counts = row[HEALTH_COUNT_COLUMNS]
        has_metrics = raw_counts.notna().any()
        requires_metrics = status_by_name[feature] in EXECUTED_STATUSES
        if not has_metrics and not requires_metrics:
            continue
        if raw_counts.isna().any():
            missing_counts = raw_counts.index[raw_counts.isna()].tolist()
            raise ValueError(f"{feature} has incomplete health metrics: {missing_counts}")

        numeric = pd.to_numeric(raw_counts, errors="coerce")
        if numeric.isna().any() or not np.isfinite(numeric.to_numpy(dtype=float)).all():
            raise ValueError(f"{feature} health metrics must be finite numbers")
        if (numeric < 0).any() or (numeric % 1 != 0).any():
            raise ValueError(f"{feature} health metrics must be non-negative integers")
        universe_rows = int(numeric["universe_rows"])
        if universe_rows <= 0:
            raise ValueError(f"{feature} universe_rows must be positive when metrics exist")
        if int(numeric["null_count"]) > universe_rows:
            raise ValueError(f"{feature} null_count cannot exceed universe_rows")


def thresholds(manifest: dict[str, Any]) -> tuple[float, float, float]:
    configured = manifest.get("thresholds", {})
    values = (
        float(configured.get("null_reject", NULL_REJECT_THRESHOLD)),
        float(
            configured.get(
                "association_suspicious", ASSOCIATION_SUSPICIOUS_THRESHOLD
            )
        ),
        float(configured.get("association_strong", ASSOCIATION_STRONG_THRESHOLD)),
    )
    expected = (
        NULL_REJECT_THRESHOLD,
        ASSOCIATION_SUSPICIOUS_THRESHOLD,
        ASSOCIATION_STRONG_THRESHOLD,
    )
    if any(not math.isclose(value, fixed, abs_tol=1e-12) for value, fixed in zip(values, expected)):
        raise ValueError(
            "Contract thresholds are fixed at null=0.80, suspicious=0.60, strong=0.80"
        )
    return expected


def normalize_sample(
    data: pd.DataFrame, manifest: dict[str, Any], output_path: Path
) -> tuple[pd.DataFrame, int, int]:
    sample_config = manifest.get("sample", {})
    max_rows = int(sample_config.get("max_rows", DEFAULT_MAX_SAMPLE_ROWS))
    seed = int(sample_config.get("seed", DEFAULT_SAMPLE_SEED))
    strategy = sample_config.get("strategy", SAMPLE_STRATEGY)
    if max_rows <= 0:
        raise ValueError("sample.max_rows must be positive")
    if strategy != SAMPLE_STRATEGY:
        raise ValueError(f"sample.strategy must be '{SAMPLE_STRATEGY}'")

    input_rows = len(data)
    if input_rows > max_rows:
        grain_columns = manifest["grain_columns"]
        hashes = pd.util.hash_pandas_object(data[grain_columns], index=False).to_numpy(
            dtype=np.uint64
        )
        hashes ^= np.uint64(seed % (2**64))
        selected_positions = np.argsort(hashes, kind="stable")[:max_rows]
        data = data.iloc[selected_positions].reset_index(drop=True)
    else:
        data = data.reset_index(drop=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    data.to_parquet(output_path, index=False)
    return data, input_rows, len(data)


def has_target(manifest: dict[str, Any]) -> bool:
    return manifest.get("target") is not None


def target_series(data: pd.DataFrame, manifest: dict[str, Any]) -> tuple[pd.Series | None, str]:
    if not has_target(manifest):
        return None, "Auditoría sin target: no se calcularon relaciones con el target."
    target_config = manifest["target"]
    target_name = target_config["column"]
    if target_name not in data.columns:
        raise ValueError("The consolidated report dataset must contain the target")

    series = data[target_name]
    observed = series.dropna()
    if observed.empty:
        raise ValueError("The target has no observed values")

    if target_config["type"] == "regression":
        if not is_numeric_dtype(series):
            raise ValueError("A regression target must be numeric")
        return pd.to_numeric(series, errors="coerce"), "Target numérico de regresión incluido."

    if is_numeric_dtype(series):
        class_count = observed.nunique()
        if class_count == 2:
            return pd.to_numeric(series, errors="coerce"), "Target binario numérico incluido."
        return None, f"Target de clasificación con {class_count} clases; se excluye de correlaciones."

    mapping = target_config.get("mapping")
    if mapping:
        observed_classes = set(observed.unique())
        if observed_classes != set(mapping.keys()) or len(observed_classes) != 2:
            return None, "El mapping debe cubrir exactamente las dos clases observadas."
        mapped = pd.to_numeric(series.map(mapping), errors="coerce")
        mapped_observed = mapped[series.notna()]
        if (
            mapped_observed.isna().any()
            or not np.isfinite(mapped_observed.to_numpy(dtype=float)).all()
            or mapped_observed.nunique() != 2
        ):
            return None, "El mapping explícito debe producir dos clases numéricas finitas."
        return mapped, "Target binario mapeado explícitamente."

    return None, "Target binario textual sin mapping explícito; se excluye de correlaciones."


def distribution_groups(
    data: pd.DataFrame, manifest: dict[str, Any]
) -> tuple[pd.Series | None, str]:
    if not has_target(manifest):
        return None, "Distribuciones globales: auditoría sin target."
    target_name = manifest["target"]["column"]
    series = data[target_name]
    target_type = manifest["target"]["type"]
    if target_type == "classification":
        class_count = series.nunique(dropna=True)
        if class_count <= 20:
            return series.fillna("<NULL>").astype(str), "Distribuciones segmentadas por clase."
        return None, f"Segmentación omitida: el target tiene {class_count} clases (>20)."

    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().sum() < 10 or numeric.nunique(dropna=True) < 2:
        return None, "Segmentación omitida: target insuficiente para cuantiles."
    quantiles = min(5, numeric.nunique(dropna=True))
    try:
        return (
            pd.qcut(numeric, q=quantiles, duplicates="drop").astype(str),
            f"Distribuciones segmentadas en {quantiles} cuantiles del target.",
        )
    except (ValueError, TypeError):
        return None, "Segmentación omitida: no fue posible calcular cuantiles estables."


def build_numeric_frame(
    data: pd.DataFrame, manifest: dict[str, Any], numeric_target: pd.Series | None
) -> tuple[pd.DataFrame, list[str], str | None]:
    available_features = [
        item["name"]
        for item in manifest["features"]
        if item.get("status") in {"CONSTRUIDA", "REUTILIZADA"}
        and item["name"] in data.columns
    ]
    numeric_features = [name for name in available_features if is_numeric_dtype(data[name])]
    frame = data[numeric_features].apply(pd.to_numeric, errors="coerce")

    target_alias = None
    if numeric_target is not None:
        target_alias = manifest["target"]["column"]
        if target_alias in frame.columns:
            target_alias = f"{target_alias}__target"
        frame[target_alias] = numeric_target
    return frame, numeric_features, target_alias


def correlation_matrices(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    if frame.empty:
        return pd.DataFrame(), pd.DataFrame()
    return frame.corr(method="pearson"), frame.corr(method="spearman")


def association_level(value: float, suspicious: float, strong: float) -> str | None:
    absolute = abs(value)
    if absolute >= strong:
        return "fuerte"
    if absolute >= suspicious:
        return "sospechosa"
    return None


def association_alerts(
    feature_names: list[str],
    target_alias: str | None,
    matrices: dict[str, pd.DataFrame],
    suspicious: float,
    strong: float,
) -> dict[str, list[str]]:
    alerts = {name: [] for name in feature_names}
    seen_pairs: set[tuple[str, str, str]] = set()

    for metric, matrix in matrices.items():
        if matrix.empty:
            continue
        for left_index, left in enumerate(feature_names):
            if left not in matrix.index:
                continue
            for right in feature_names[left_index + 1 :]:
                if right not in matrix.columns:
                    continue
                value = matrix.loc[left, right]
                if pd.isna(value):
                    continue
                level = association_level(float(value), suspicious, strong)
                if level:
                    key = (left, right, metric)
                    if key not in seen_pairs:
                        message = f"{metric}: redundancia {level} con {right} (r={value:.3f})"
                        alerts[left].append(message)
                        alerts[right].append(
                            f"{metric}: redundancia {level} con {left} (r={value:.3f})"
                        )
                        seen_pairs.add(key)

            if target_alias and target_alias in matrix.columns:
                value = matrix.loc[left, target_alias]
                if pd.notna(value):
                    level = association_level(float(value), suspicious, strong)
                    if level:
                        alerts[left].append(
                            f"{metric}: posible leakage {level} con target (r={value:.3f})"
                        )
    return alerts


def numeric_health_value(row: pd.Series, column: str) -> float | None:
    value = row.get(column)
    if pd.isna(value):
        return None
    return float(value)


def build_verdicts(
    manifest: dict[str, Any],
    data: pd.DataFrame,
    health: pd.DataFrame,
    association_messages: dict[str, list[str]],
    null_reject: float,
) -> pd.DataFrame:
    health_by_feature = health.set_index("feature", drop=False)
    rows: list[dict[str, Any]] = []

    for item in manifest["features"]:
        name = item["name"]
        status = item["status"]
        reason = item.get("reason", "")
        alerts = list(association_messages.get(name, []))
        null_rate = math.nan

        health_row = health_by_feature.loc[name]
        universe_rows = numeric_health_value(health_row, "universe_rows")
        output_rows = numeric_health_value(health_row, "output_rows")
        null_count = numeric_health_value(health_row, "null_count")
        duplicates = numeric_health_value(health_row, "duplicate_grain_rows")

        if universe_rows is not None and universe_rows > 0 and null_count is not None:
            null_rate = null_count / universe_rows

        if health_row[HEALTH_COUNT_COLUMNS].notna().any():
            inf_count = numeric_health_value(health_row, "inf_count") or 0
            denominator_zero = numeric_health_value(
                health_row, "denominator_zero_count"
            ) or 0
            out_of_range = numeric_health_value(health_row, "out_of_range_count") or 0
            distinct_count = numeric_health_value(health_row, "distinct_count")
            if inf_count > 0:
                alerts.append(f"{int(inf_count)} valores infinitos")
            if denominator_zero > 0:
                alerts.append(f"{int(denominator_zero)} denominadores cero")
            if out_of_range > 0:
                alerts.append(f"{int(out_of_range)} valores fuera de rango declarado")
            if distinct_count is not None and distinct_count <= 1:
                alerts.append("varianza cero o cardinalidad no nula <= 1")

        if status in EXECUTED_STATUSES:
            if name not in data.columns:
                status = "NO FABRICABLE"
                reason = "La columna no está presente en el dataset consolidado."
            elif universe_rows is None or universe_rows <= 0 or output_rows is None:
                status = "NO FABRICABLE"
                reason = "La query no produjo una población evaluable."
            elif output_rows != universe_rows:
                status = "NO FABRICABLE"
                reason = "La query no preservó todas las filas del universo."
            elif duplicates and duplicates > 0:
                status = "NO FABRICABLE"
                reason = "La query produjo duplicados en el grano."
            elif null_count is None:
                status = "NO FABRICABLE"
                reason = "La métrica null_count no está disponible."
            elif null_rate >= null_reject:
                status = "NO FABRICABLE"
                reason = (
                    f"Nulidad {null_rate:.1%}, igual o superior al límite "
                    f"{null_reject:.0%}."
                )

        rows.append(
            {
                "feature": name,
                "status": status,
                "status_label": STATUS_LABELS[status],
                "source_kind": item.get("source_kind", "unknown"),
                "source": item.get("source", ""),
                "sql_path": item.get("sql_path", ""),
                "null_rate": null_rate,
                "reason": reason,
                "alerts": " | ".join(dict.fromkeys(alerts)) if alerts else "",
            }
        )
    return pd.DataFrame(rows)


def save_figure(fig: plt.Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_health(health: pd.DataFrame, feature_order: list[str], path: Path) -> bool:
    selected = health[health["feature"].isin(feature_order)].copy()
    if selected.empty:
        return False
    selected = selected.set_index("feature").reindex(feature_order).dropna(how="all")
    if selected.empty:
        return False

    denominator = pd.to_numeric(selected["universe_rows"], errors="coerce").replace(0, np.nan)
    metrics = {
        "Nulos": pd.to_numeric(selected["null_count"], errors="coerce") / denominator,
        "Inf": pd.to_numeric(selected["inf_count"], errors="coerce") / denominator,
        "Denominador cero": pd.to_numeric(
            selected["denominator_zero_count"], errors="coerce"
        )
        / denominator,
        "Fuera de rango": pd.to_numeric(selected["out_of_range_count"], errors="coerce")
        / denominator,
    }

    y = np.arange(len(selected))
    bar_height = 0.18
    fig, ax = plt.subplots(figsize=(11, max(4, len(selected) * 0.55)))
    for index, (label, values) in enumerate(metrics.items()):
        offset = (index - 1.5) * bar_height
        ax.barh(y + offset, values.fillna(0).to_numpy(), height=bar_height, label=label)
    ax.set_yticks(y, selected.index)
    ax.set_xlabel("Proporción sobre el universo")
    ax.set_xlim(left=0)
    ax.set_title("Degradación y salud de las queries")
    ax.legend(loc="best")
    ax.grid(axis="x", alpha=0.2)
    fig.tight_layout()
    save_figure(fig, path)
    return True


def plot_heatmap(matrix: pd.DataFrame, title: str, path: Path) -> bool:
    if matrix.empty:
        return False
    size = max(6, min(16, 0.7 * len(matrix.columns) + 3))
    fig, ax = plt.subplots(figsize=(size, size))
    image = ax.imshow(matrix.to_numpy(dtype=float), cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_xticks(range(len(matrix.columns)), matrix.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(matrix.index)), matrix.index)
    ax.set_title(title)
    if len(matrix.columns) <= 15:
        for row in range(len(matrix.index)):
            for column in range(len(matrix.columns)):
                value = matrix.iat[row, column]
                if pd.notna(value):
                    ax.text(column, row, f"{value:.2f}", ha="center", va="center", fontsize=8)
    fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    save_figure(fig, path)
    return True


def safe_filename(name: str) -> str:
    return "".join(character if character.isalnum() or character in "-_" else "_" for character in name)


def plot_distribution(
    data: pd.DataFrame,
    feature: str,
    groups: pd.Series | None,
    path: Path,
) -> bool:
    if feature not in data.columns:
        return False
    series = data[feature]
    segmented = groups is not None
    category_note = ""
    fig, ax = plt.subplots(figsize=(10, 5.5))

    if is_numeric_dtype(series):
        numeric = pd.to_numeric(series, errors="coerce")
        if groups is not None:
            frame = pd.DataFrame({"value": numeric, "group": groups}).dropna(subset=["value"])
            candidate_labels = list(frame["group"].dropna().astype(str).unique())[:20]
            grouped_values = [
                (label, frame.loc[frame["group"].astype(str) == label, "value"].to_numpy())
                for label in candidate_labels
            ]
            grouped_values = [(label, values) for label, values in grouped_values if len(values)]
            if grouped_values:
                labels, values = zip(*grouped_values)
                ax.boxplot(values, tick_labels=labels, showfliers=False)
                ax.tick_params(axis="x", rotation=45)
                ax.set_xlabel("Segmento del target")
            else:
                ax.hist(numeric.dropna(), bins=40)
        else:
            ax.hist(numeric.dropna(), bins=40)
        ax.set_ylabel(feature)
    else:
        categorical = series.fillna("<NULL>").astype(str)
        counts = categorical.value_counts()
        top = counts.head(15).index
        hidden_categories = max(0, len(counts) - len(top))
        if hidden_categories:
            category_note = f"; {hidden_categories} categorías agrupadas en <OTROS>"
        reduced = categorical.where(categorical.isin(top), "<OTROS>")
        if groups is not None:
            cross = pd.crosstab(groups.astype(str), reduced, normalize="index")
            if not cross.empty:
                cross.plot(kind="bar", stacked=True, ax=ax, width=0.85)
                ax.set_ylabel("Proporción dentro del segmento")
                ax.legend(title=feature, bbox_to_anchor=(1.02, 1), loc="upper left")
            else:
                reduced.value_counts(normalize=True).plot(kind="bar", ax=ax)
        else:
            reduced.value_counts(normalize=True).plot(kind="bar", ax=ax)
            ax.set_ylabel("Proporción")
        ax.tick_params(axis="x", rotation=45)

    distribution_scope = "segmentada por target" if segmented else "global"
    ax.set_title(f"Distribución {distribution_scope} de {feature}{category_note}")
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    save_figure(fig, path)
    return True


def image_data_uri(path: Path) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def dataframe_html(frame: pd.DataFrame, columns: list[str] | None = None) -> str:
    display = frame[columns].copy() if columns else frame.copy()
    return display.to_html(index=False, escape=True, classes="dataframe", border=0)


def build_html(
    manifest: dict[str, Any],
    verdicts: pd.DataFrame,
    health: pd.DataFrame,
    figure_paths: list[tuple[str, Path]],
    target_note: str,
    distribution_note: str,
    sample_rows: int,
    input_rows: int,
    numeric_features: list[str],
) -> str:
    counts = verdicts["status"].value_counts().to_dict()
    alerts_count = int(verdicts["alerts"].fillna("").ne("").sum())
    construction_period = manifest.get("evaluation_period", {})
    title = html.escape(str(manifest.get("title", "Auditoría de features")))
    association_scope = (
        "Las asociaciones describen riesgo de redundancia o leakage; no prueban causalidad."
        if has_target(manifest)
        else "Auditoría sin target: las asociaciones describen solo redundancia entre features."
    )

    cards = "".join(
        f'<div class="card"><strong>{html.escape(label)}</strong><span>{counts.get(status, 0)}</span></div>'
        for status, label in STATUS_LABELS.items()
    )
    figures = "".join(
        f'<section><h2>{html.escape(label)}</h2><img src="{image_data_uri(path)}" alt="{html.escape(label)}"></section>'
        for label, path in figure_paths
        if path.exists()
    )
    verdict_table = dataframe_html(
        verdicts,
        ["feature", "status_label", "source", "null_rate", "reason", "alerts", "sql_path"],
    )
    health_table = dataframe_html(health)

    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root {{ color-scheme: light; --ink:#17202a; --muted:#5d6d7e; --line:#d5d8dc; --accent:#1f618d; }}
body {{ margin:0; font-family:Inter,system-ui,-apple-system,sans-serif; color:var(--ink); background:#f7f9f9; }}
main {{ max-width:1200px; margin:auto; padding:32px; }}
h1,h2 {{ color:#154360; }}
.meta {{ color:var(--muted); }}
.cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:12px; margin:24px 0; }}
.card {{ background:white; border:1px solid var(--line); border-radius:10px; padding:16px; display:flex; flex-direction:column; gap:8px; }}
.card span {{ font-size:2rem; color:var(--accent); }}
section {{ background:white; border:1px solid var(--line); border-radius:10px; padding:20px; margin:18px 0; overflow:auto; }}
img {{ display:block; max-width:100%; height:auto; margin:auto; }}
table {{ border-collapse:collapse; width:100%; font-size:0.9rem; }}
th,td {{ border-bottom:1px solid var(--line); padding:8px; text-align:left; vertical-align:top; }}
th {{ background:#eaf2f8; position:sticky; top:0; }}
code {{ background:#edf2f4; padding:2px 5px; border-radius:4px; }}
</style>
</head>
<body><main>
<h1>{title}</h1>
<p class="meta">Handoff: {html.escape(str(manifest.get('handoff_path', '—')))} · Período: {html.escape(str(construction_period.get('start', '—')))} a {html.escape(str(construction_period.get('end', '—')))}</p>
<div class="cards">{cards}</div>
<section><h2>Lectura ejecutiva</h2>
<p>Se auditaron {len(verdicts)} features. {alerts_count} presentan al menos una alerta descriptiva. Las alertas de salud o asociación no descartan; la nulidad igual o superior a 80%, la pérdida del grano o una ejecución imposible sí afectan fabricabilidad.</p>
<p>Dataset visual: {sample_rows:,} filas persistidas desde {input_rows:,} filas recibidas por el auditor. Features numéricas en Pearson/Spearman: {len(numeric_features)}.</p>
<p>{html.escape(target_note)}</p>
<p>{html.escape(distribution_note)}</p></section>
<section><h2>Veredicto final</h2>{verdict_table}</section>
<section><h2>Método y límites</h2>
<ul><li>Métricas de salud: universo completo informado por data-explorer.</li><li>Gráficos y correlaciones: muestra común persistida, máximo configurable (default 150.000).</li><li>Bandas: 0.60–0.80 sospechosa; ≥0.80 fuerte, usando valor absoluto.</li><li>Pearson y Spearman solo usan columnas numéricas. Categóricas se evalúan por salud y distribución.</li><li>{association_scope}</li></ul></section>
{figures}
<section><h2>Métricas full-period</h2>{health_table}</section>
</main></body></html>"""


def main() -> int:
    args = parse_args()
    output_dir = args.output_dir.resolve()
    data_dir = output_dir / "data"
    figures_dir = output_dir / "figures"
    data_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    validate_manifest(manifest)
    null_reject, suspicious, strong = thresholds(manifest)

    raw_data = load_table(args.data)
    health = pd.read_csv(args.health)
    validate_health(health, manifest)

    grain_columns = manifest["grain_columns"]
    required_columns = list(grain_columns)
    if has_target(manifest):
        required_columns.append(manifest["target"]["column"])
    missing_columns = [column for column in required_columns if column not in raw_data.columns]
    if missing_columns:
        raise ValueError(f"Report dataset missing required columns: {missing_columns}")
    if raw_data.duplicated(grain_columns).any():
        raise ValueError("Report dataset contains duplicate grain rows")

    normalized_data_path = data_dir / "report_dataset.parquet"
    data, input_rows, sample_rows = normalize_sample(raw_data, manifest, normalized_data_path)

    numeric_target, target_note = target_series(data, manifest)
    frame, numeric_features, target_alias = build_numeric_frame(data, manifest, numeric_target)
    pearson, spearman = correlation_matrices(frame)
    pearson.to_csv(data_dir / "pearson_correlations.csv")
    spearman.to_csv(data_dir / "spearman_correlations.csv")

    matrices = {"Pearson": pearson, "Spearman": spearman}
    messages = association_alerts(
        numeric_features, target_alias, matrices, suspicious, strong
    )
    verdicts = build_verdicts(manifest, data, health, messages, null_reject)
    verdicts.to_csv(data_dir / "verdicts.csv", index=False)
    health.to_csv(data_dir / "health_metrics.csv", index=False)

    figure_paths: list[tuple[str, Path]] = []
    inventory_features = [item["name"] for item in manifest["features"]]
    available_features = [
        item["name"]
        for item in manifest["features"]
        if item.get("status") in EXECUTED_STATUSES
    ]
    health_path = figures_dir / "health.png"
    if plot_health(health, inventory_features, health_path):
        figure_paths.append(("Degradación y salud", health_path))

    pearson_path = figures_dir / "pearson_heatmap.png"
    if plot_heatmap(pearson, "Correlación de Pearson", pearson_path):
        figure_paths.append(("Heatmap de Pearson", pearson_path))

    spearman_path = figures_dir / "spearman_heatmap.png"
    if plot_heatmap(spearman, "Correlación de Spearman", spearman_path):
        figure_paths.append(("Heatmap de Spearman", spearman_path))

    groups, distribution_note = distribution_groups(data, manifest)
    for feature in available_features:
        distribution_path = figures_dir / f"distribution_{safe_filename(feature)}.png"
        if plot_distribution(data, feature, groups, distribution_path):
            figure_paths.append((f"Distribución — {feature}", distribution_path))

    report = build_html(
        manifest,
        verdicts,
        health,
        figure_paths,
        target_note,
        distribution_note,
        sample_rows,
        input_rows,
        numeric_features,
    )
    (output_dir / "feature_report.html").write_text(report, encoding="utf-8")

    print(f"Report: {output_dir / 'feature_report.html'}")
    print(f"Verdicts: {data_dir / 'verdicts.csv'}")
    print(f"Sample rows: {sample_rows:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
