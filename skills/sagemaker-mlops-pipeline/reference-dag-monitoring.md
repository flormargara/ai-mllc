# Reference: monitoring pipeline (DAG-3)

Load when implementing, modifying, or debugging any monitoring pipeline step.

## Architecture

```
ingestion → ┬─ drift ──────────┬─ report
             └─ performance ───┘
```

Drift and performance run in parallel (or sequentially depending on config); report waits for both.

## Prerequisites

Before building monitoring, you need:
1. **Training artifacts in S3** — `X_train.csv`, `y_test.csv`, `scores_probas.csv` (reference baseline from MLflow)
2. **Ground truth** available in Athena table (with natural delay)
3. **Inference predictions** in Athena table

**Critical**: Reference artifacts must point to data that generated the CURRENT production model. If you point to the latest training run that "lost" the competition, you're measuring drift against a phantom baseline.

## Folder structure

```
pipelines/monitoring_pipeline/
├── ingestion/
│   ├── ingestion.py
│   ├── config_ingestion.py
│   ├── ground_truth.sql
│   ├── inference.sql
│   └── utils/           # legacy projects
├── drift/
│   ├── drift.py
│   └── config_drift.py
├── performance/
│   ├── performance.py
│   └── config_performance.py
└── report/
    └── report.py
```

## Step contracts

### ingestion

**Purpose**: Execute SQL queries against Athena to extract ground truth and inference predictions for the monitoring period.

**Two SQL queries**:

`ground_truth.sql`:
```sql
-- Must return: identifier_column + target_column
-- {fecha} auto-replaced by framework
SELECT
    cod_persona,
    flag_mora
FROM apps.tabla_ground_truth
WHERE partition_date = '{fecha}'
```

`inference.sql`:
```sql
-- Must return: identifier_column + score + prediction
SELECT
    cod_persona,
    score_proba AS scores,
    pred_binaria AS predictions
FROM apps.tabla_predicciones
WHERE partition_date = '{fecha}'
```

**Critical rule**: Same client identifier in BOTH queries. If ground truth uses `cod_persona` and predictions use `id_cliente`, the join produces NaN and pipeline fails.

**Key functions**: `read_query_to_df()`, `load_inference()`, `safe_save_csv()`

**Outputs**: `ground_truth.csv`, `inference_data.csv`

### drift

**Purpose**: Compare reference distributions (training) vs current (inference) to detect statistical drift.

**Pattern**:
```python
from mlops_utils_package.drift_utils import generate_comprehensive_drift_report
from mlops_utils_package.metrics_utils import DriftDynamoDBManager
from mlops_utils_package.result_loaders import safe_save_json

drift_results = generate_comprehensive_drift_report(
    X_train_path="/opt/ml/processing/input/artifacts/X_train.csv",
    preprocessed_data_path="/opt/ml/processing/input/ingestion/preprocessed.csv",
    score_probas_path="/opt/ml/processing/input/artifacts/scores_probas.csv",
    datos_inferencia_path="/opt/ml/processing/input/ingestion/inference_data.csv",
    report_path="/opt/ml/processing/output/drift_report.html",
    drift_threshold=0.05,
    sample_size=1000,
    id_columns=["cod_persona"],
    prediction_mapping={"reference": "score", "current": "scores"},
    stattest_numerical="ks",
    stattest_categorical="psi",
    drift_share_threshold=0.1,
)

safe_save_json(drift_results, os.path.join(output_path, "drift_results.json"))
```

**Parameters**:

| Parameter | Default | Controls |
|-----------|---------|----------|
| `drift_threshold` | `0.05` | p-value/score above which drift declared. Float or dict per test |
| `stattest_numerical` | `'ks'` | `ks`, `wasserstein`, `kl_div`, `t_test` |
| `stattest_categorical` | `'psi'` | `psi`, `chisquare`, `jensenshannon` |
| `drift_share_threshold` | `0.1` | Fraction of features with drift before global drift flag |
| `sample_size` | `1000` | Rows sampled for analysis |

**Output dict**:
```python
{
    "feature_drift": bool,
    "feature_drift_details": {
        "drifted_features": ["feat1", "feat2"],
        "drift_scores": {"feat1": 0.12, "feat2": 0.08}
    },
    "prediction_drift": bool
}
```

**Artifacts input**: `["artifacts", "artifacts"]` in `processing_inputs` auto-downloads production model's training data from MLflow (X_train, y_test, scores_probas).

### performance

**Purpose**: Calculate current metrics vs training baseline. Determine if degradation occurred.

**Variables to adapt per project**:
```python
current_target_name     = "client_type"    # target column in ground_truth.csv
reference_target_name   = "client_type"    # target column in y_test.csv
current_score_name      = "scores"         # score column in inference_data.csv
reference_score_name    = "score"          # score column in scores_probas.csv
prediction_element_name = "cod_persona"    # identifier for join
```

**Pattern**:
```python
from mlops_utils_package.metrics_utils import MetricsCalculator
from mlops_utils_package.result_loaders import safe_load_csv, safe_save_json, safe_save_csv

calc = MetricsCalculator(
    y_true=df["target"], y_score=df["score"], y_pred=df["pred"],
    data=df, target="target", target_score="score", beta=0.5,
)
metrics = calc.calculate_metrics("classification", metrics_list)
calc.store_metrics_dynamodb(metrics=metrics, timestamp=execution_date)
```

**decision_function**: Custom logic to set `degradation_detected` boolean.

**Outputs**: `performance_results.json`, `metricas.csv`

### report

**Purpose**: Consolidate results, notify via Slack, optionally trigger retraining.

**Pattern**:
```python
from mlops_utils_package.monitoring_results_orchestration import (
    MonitoringContext, RetrainingPolicy, monitoring_results_manager
)
from mlops_utils_package.result_loaders import safe_load_json, safe_load_csv

drift_results = safe_load_json(os.path.join(drift_path, "drift_results.json"))
performance_results = safe_load_json(os.path.join(performance_path, "performance_results.json"))
metricas = safe_load_csv(os.path.join(performance_path, "metricas.csv"))

context = MonitoringContext(
    project_id=os.getenv("PROJECT_NAME"),
    degradation_detected=performance_results.get("degradation_detected", False),
    feature_drift_detected=drift_results.get("feature_drift", False),
    prediction_drift_detected=drift_results.get("prediction_drift", False),
    metrics_df=metricas,
    drift_summary=drift_results,
)
policy = RetrainingPolicy(
    on_degradation=False,
    on_feature_drift=False,
    on_prediction_drift=False,
)
monitoring_results_manager(context, policy)
```

**RetrainingPolicy**: Start with all `False` (monitor + notify only). Activate auto-retrain once thresholds validated.

**Do NOT** call Slack directly — `monitoring_results_manager` handles all notifications.

## Partial monitoring

### Only drift (no ground truth yet)

Remove `performance` task entirely from config.yml + from report's `import_objects_from`/`dependencies`.

```python
# report.py — drift only
context = MonitoringContext(
    project_id=os.getenv("PROJECT_NAME"),
    feature_drift_detected=drift_results.get('feature_drift', False),
    prediction_drift_detected=drift_results.get('prediction_drift', False),
    drift_summary=drift_results,
)
policy = RetrainingPolicy(on_feature_drift=False, on_prediction_drift=False)
monitoring_results_manager(context, policy)
```

### Only performance (no training artifacts for drift)

Remove `drift` task entirely.

```python
# report.py — performance only
context = MonitoringContext(
    project_id=os.getenv("PROJECT_NAME"),
    degradation_detected=degradation_detected,
    metrics_df=metricas,
)
policy = RetrainingPolicy(on_degradation=False)
monitoring_results_manager(context, policy)
```

## Slack notifications

- **Dev**: DMs only (to `mails` addresses)
- **Prod**: channels + DMs
- Channel must exist and have `@mlops-bot` invited
- Messages auto-generated by `monitoring_results_manager`

### Message types

**Performance degradation**:
```
⚠️ [project] Degradación de performance detectada
   AUC: 0.71 (ref: 0.82) → Δ -13%
   KS:  0.34 (ref: 0.45) → Δ -24%
```

**Drift detected**:
```
🚨 Drift Report - project
⚠️ Feature Drift: DETECTED
📊 Top 5 Features: ingresos_netos: 0.18, saldo_promedio: 0.12...
```

**All OK**:
```
✅ Drift Report - project
✅ Feature Drift: Not detected
✅ Prediction Drift: Not detected
```

## Config.yml example (production)

```yaml
DAG-3:
  global_variables:
    ATHENA_REGION: "us-east-1"
    ATHENA_CATALOG: "AwsDataCatalogLake"
    NOMBRE_PROYECTO: "project"
    OUTPUT_PATH_LOCAL: "/opt/ml/processing/output/"
    INPUT_PATH_LOCAL: "/opt/ml/processing/input/"
    CONFIG_CODE_PATH_LOCAL: "/opt/ml/processing/input/config/"
    SLACK_CHANNEL: "channel"
    PIPELINE_TYPE: "monitoring"
  default_args:
    pipeline: "monitoring"
    description: "Pipeline de monitoreo"
  schedule_interval: "0 7 7 * *"
  retries: 3
  retry_delay_sec: 86400
  mlflow_models:
    - ['model-name', 1]
  docker_image_tag: latest
  tasks:
    ingestion:
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.large"
        execution_code: "ingestion.py"
        processing_inputs:
          - ["code", "ingestion.py"]
          - ["config", "config_ingestion.py"]
          - ["ground_truth", "ground_truth.sql"]
          - ["inference_data", "inference.sql"]
        import_objects_from: ""
    drift:
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.xlarge"
        execution_code: "drift.py"
        processing_inputs:
          - ["code", "drift.py"]
          - ["config", "config_drift.py"]
          - ["artifacts", "artifacts"]
        import_objects_from:
          - "ingestion"
      dependencies:
        - "ingestion"
    performance:
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.large"
        execution_code: "performance.py"
        processing_inputs:
          - ["code", "performance.py"]
          - ["config", "config_performance.py"]
        import_objects_from:
          - "ingestion"
      dependencies:
        - "ingestion"
    report:
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.large"
        execution_code: "report.py"
        processing_inputs:
          - ["code", "report.py"]
        import_objects_from:
          - "drift"
          - "performance"
      dependencies:
        - "drift"
        - "performance"
```

## Schedule considerations

`schedule_interval` defines how often you receive monitoring report. The ground truth delay logic is handled in SQL queries (e.g., `WHERE partition_date = date_sub('{fecha}', 30)`).

## When to retrain — decision matrix

| Feature Drift | Performance Drop | Action |
|---|---|---|
| No | No | Nothing — model stable |
| Yes | No | Watch — data shifted but model still accurate |
| No | Yes | Investigate — possible concept drift or data quality |
| Yes | Yes | Retrain — clear degradation |
