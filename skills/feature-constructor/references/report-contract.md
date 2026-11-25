# Contrato del reporte reproducible

Leé esta referencia antes de crear el manifest, preparar datos o ejecutar el auditor. El script
[`../scripts/audit_features.py`](../scripts/audit_features.py) no consulta Athena: solo procesa los
artefactos locales que **athena-lake-explorer** dejó validados.

## Estructura

```text
<ubicación>/
├── FEATURE_CONSTRUCTION.md
├── report_manifest.json
├── sql/
│   ├── approved/<feature>.sql
│   ├── approved/report_dataset.sql
│   └── candidates/
├── data/
│   ├── report_dataset.parquet
│   ├── health_metrics.csv
│   ├── pearson_correlations.csv
│   ├── spearman_correlations.csv
│   └── verdicts.csv
├── figures/
├── athena/
├── audit_features.py
└── feature_report.html
```

## `report_manifest.json`

```json
{
  "title": "Auditoría de features — caso",
  "handoff_path": "/ruta/FEATURE_HANDOFF.md",
  "universe_source": "catalog.schema.universe o ruta SQL",
  "grain_columns": ["entity_id", "reference_date"],
  "reference_column": "reference_date",
  "evaluation_period": {"start": "2026-01-01", "end": "2026-06-30"},
  "target": {
    "column": "target",
    "type": "classification",
    "mapping": null
  },
  "sample": {
    "population_rows": 1000000,
    "max_rows": 150000,
    "strategy": "deterministic hash over grain",
    "seed": 1729
  },
  "thresholds": {
    "null_reject": 0.8,
    "association_suspicious": 0.6,
    "association_strong": 0.8
  },
  "features": [
    {
      "name": "feature_a",
      "source_kind": "constructed",
      "status": "CONSTRUIDA",
      "source": "catalog.schema.table",
      "sql_path": "sql/approved/feature_a.sql",
      "reason": "Query ejecutada y grano preservado"
    },
    {
      "name": "feature_fs",
      "source_kind": "feature_store",
      "status": "REUTILIZADA",
      "source": "FEATURE_GROUP.COLUMN",
      "sql_path": "sql/approved/feature_fs.sql",
      "reason": "Columna publicada seleccionada literalmente"
    },
    {
      "name": "feature_blocked",
      "source_kind": "constructed",
      "status": "HANDOFF INCOMPLETO",
      "source": "catalog.schema.table",
      "sql_path": null,
      "reason": "Pendiente explícito en temporalidad"
    }
  ]
}
```

`target` va solo en modo supervisado. En modo sin target el manifest omite la clave (o la deja en
`null`) y el auditor no corre ningún análisis que lea el target.

Las bandas y el umbral de nulidad son parte fija del contrato: el auditor rechaza manifests que
intenten cambiar `0.80`, `0.60` o `0.80`. `mapping` solo se usa para un target binario textual y
debe venir explícitamente del usuario, por ejemplo `{"no": 0, "si": 1}`. No codifiques targets
multiclase para correlación.

## `health_metrics.csv`

Una fila por feature del handoff y estas columnas exactas:

| Columna | Significado |
|---|---|
| `feature` | Nombre exacto del handoff |
| `universe_rows` | Filas del universo completo en el período |
| `output_rows` | Filas devueltas por la query individual |
| `null_count` | Valores nulos sobre el universo |
| `inf_count` | `+Inf` y `-Inf` detectados |
| `denominator_zero_count` | Filas cuyo denominador fue cero; 0 si no aplica |
| `out_of_range_count` | Fuera de límites declarados; 0 si no hay límites |
| `distinct_count` | Cardinalidad no nula |
| `duplicate_grain_rows` | Filas extra por claves duplicadas |

Para `HANDOFF INCOMPLETO`, los conteos pueden estar vacíos. Para una feature ejecutada deben ser
enteros no negativos. `null_rate` se calcula como `null_count / universe_rows`; `>= 0.80` fuerza
`NO FABRICABLE`. Cero filas, desalineación de filas o duplicados también fuerzan ese estado.

## Datos para Python

`report_dataset.parquet` contiene claves, todas las features `CONSTRUIDA` o `REUTILIZADA` y, solo en
modo supervisado, el target.
Usá una muestra común y determinista de hasta `sample.max_rows` (default 150.000). Conservá tipos
nativos. Las categóricas permanecen categóricas; no las conviertas en códigos ordinales.

El script vuelve a aplicar el límite de muestra como defensa y reescribe el Parquet normalizado. La
persistencia en Parquet requiere un engine disponible (`pyarrow` o `fastparquet`).

## Ejecución

Desde `<ubicación>`:

```bash
python audit_features.py \
  --manifest report_manifest.json \
  --data data/report_dataset.parquet \
  --health data/health_metrics.csv \
  --output-dir .
```

Outputs deterministas:

- `data/verdicts.csv`;
- `data/pearson_correlations.csv`;
- `data/spearman_correlations.csv`;
- `figures/health.png`, heatmaps y una distribución por feature disponible;
- `feature_report.html` autocontenido.

## Lectura de asociaciones

El auditor calcula Pearson y Spearman sobre features numéricas. En modo sin target las matrices son
solo feature-feature. En modo supervisado incluye el target cuando ya es numérico o tiene mapping
binario explícito. Las categóricas y targets multiclase se excluyen de los heatmaps, pero mantienen
salud y distribuciones.

Para cualquiera de las dos métricas y usando valor absoluto:

- `< 0.60`: sin alerta;
- `0.60 <= |r| < 0.80`: asociación sospechosa;
- `|r| >= 0.80`: redundancia fuerte entre features o, en modo supervisado, posible leakage fuerte
  contra target.

La correlación no cambia estados. Si Pearson y Spearman difieren, el reporte conserva ambas; no
elige la que favorece una conclusión.

## Distribuciones

- Modo sin target: distribución global de cada feature, sin segmentar.
- Clasificación: segmentá por clase del target.
- Regresión: segmentá visualmente por cuantiles del target cuando haya suficientes valores.
- Feature numérica: boxplot por segmento; si no puede segmentarse, histograma global.
- Feature categórica: barras normalizadas de las categorías más frecuentes por segmento.

Limitá etiquetas y categorías para legibilidad, pero registrá en el texto cualquier truncamiento.

## `FEATURE_CONSTRUCTION.md`

Debe enlazar:

1. handoff y parámetros operativos;
2. inventario exacto de features;
3. fuentes y verificaciones delegadas;
4. SQL candidato/aprobado;
5. período, población y muestra;
6. métricas full-period;
7. veredictos y blockers;
8. rutas del HTML, Parquet, CSVs y figuras;
9. limitaciones o campos no evaluables.

El HTML resume evidencia; este documento conserva provenance y decisiones de construcción.
