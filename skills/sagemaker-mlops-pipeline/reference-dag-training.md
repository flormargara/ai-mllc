# Reference: training pipeline (DAG-1)

Load when implementing, modifying, or debugging any training pipeline step.

## Architecture

Two valid architectures:

### Full template (with bifurcations — candidate vs production comparison)

```
ingestion → preprocessing → ┬─ training ──────────┬─ test ──────┬─ performance → report
                            │                     │             │
                            └─ preprocRef ────────└─ testRef ───┘
```

`preprocRef`/`testRef` use `ArtifactLoader.get_production_artifacts()` to retrieve production model artifacts and generate reference predictions. Performance compares both sets.

### Simplified (linear — common in production)

```
inges → prepr → split → train → test → perfo → repor
```

No bifurcations. `test` loads production model via `artifacts` input and compares against candidate on same OOT data.

**Choose based on**: whether you need head-to-head candidate vs production comparison with independently processed data, or simpler evaluation with shared preprocessing.

## Folder structure

```
pipelines/training_pipeline/
├── inges/
│   ├── ingesta_entrenamiento.py
│   ├── config_ingesta_entrenamiento.py
│   ├── querys/
│   └── utils/              # legacy projects only
├── prepr/
│   ├── preprocessing.py
│   ├── config_preprocessing.py
│   └── features_seleccionadas.csv
├── split/
│   ├── splitting_entrenamiento.py
│   └── config_splitting.py
├── train/
│   ├── training.py
│   └── config_training.py
├── test/
│   ├── test.py
│   └── config_test.py
├── perfo/
│   ├── performance.py
│   └── config_performance.py
└── repor/
    ├── report.py
    └── config_report.py
```

Task folder names MUST match `tasks` keys in config.yml exactly.

## Step contracts

### ingestion (`inges`)

**Purpose**: Extract universe from Athena, optionally write to inbound for feature extraction via classifier pattern.

**Inputs**:
- SQL files from `querys/` folder
- Config from `config_ingesta_entrenamiento.py`

**Outputs** (to `OUTPUT_PATH_LOCAL`):
- Standard template: `X_train_crudo.csv`, `y_train_crudo.csv`, `X_test_crudo.csv`, `y_test_crudo.csv`
- Projects with split step: `ingesta_entrenamiento_{YYYYMMDD}.parquet` (single dataset)

**Key functions**: `read_query_to_df(sql)`, `send_to_lake()`, `esperar_particion_consultable()`, `safe_save_csv()`

**Classifier pattern** (when write-then-read needed):
1. Write universe CSV → `send_to_lake(file_name, df, company_name)`
2. CSV includes `run_id` column tagging this pipeline run
3. Poll with `esperar_particion_consultable(partition_column, partition_value=run_id)`
4. Run feature extraction query filtered by `run_id`

### preprocessing (`prepr`)

**Purpose**: Clean data, engineer features, fit transformers on training set, apply to all sets.

**Inputs**:
- Raw data from `inges` via `import_objects_from`
- `features_seleccionadas.csv` — feature selection list
- Config module

**Outputs**:
- `preprocesado_entrenamiento_{YYYYMMDD}.parquet` or `X_train.csv`, `X_test.csv`, `y_train.csv`, `y_test.csv`
- Artifacts: `imputer.pkl`, `scaler.pkl` (saved to OUTPUT_PATH for MLflow)

**Key functions**: `safe_load_csv()`, `safe_save_csv()`

**Rules**:
- Fit transformers on TRAIN only, transform both train and test
- Export `.pkl` artifacts — vital for inference and MLflow

### split (`split`) — optional

**Purpose**: Train/validation/OOT splits with stable keys.

**Inputs**: Preprocessed dataset from `prepr`

**Outputs**: `train_{DATE}.parquet`, `oot_{DATE}.parquet` (or `X_oot.parquet`, `y_oot.parquet`, `ids_oot.parquet`)

### training (`train`)

**Purpose**: Train model, optimize hyperparams, log to MLflow.

**Inputs**:
- Splits from `split` (or preprocessed from `prepr`)
- `features_seleccionadas.csv`

**Outputs**:
- Model: `{model_name}.joblib`
- Predictions: `scores_probas.csv`

**Mandatory pattern**:
```python
from mlops_utils_package.mlflow_manager import setup_mlflow, log_training_run
from mlops_utils_package.metrics_utils import MetricsCalculator

setup_mlflow()

# Train model...
# Calculate metrics with MetricsCalculator...

artifact_map = {
    "training_data": [X_train_path, y_train_path, X_test_path, y_test_path, scores_path],
    "deploy": [model_path, imputer_path, scaler_path, features_csv_path],
}
log_training_run(params=best_params, metrics=metrics_values, artifact_paths=artifact_map, tags=custom_tags)
```

**Critical**: `"deploy"` content becomes `model.tar.gz` for inference. `"training_data"` is traceability only.

### test (`test`)

**Purpose**: Generate predictions using production model on OOT data for comparison.

**Inputs**:
- OOT data from `train` or `split`
- Production model via `artifacts` input (`ArtifactLoader`)

**Outputs**: `scores_probas.csv` (candidate), `scores_probas_p.csv` (reference/production)

**First-run fallback**: `ArtifactLoader.get_production_artifacts()` auto-falls back to current pipeline's own artifacts when no production model exists.

### performance (`perfo`)

**Purpose**: Compare candidate vs production metrics. Apply decision function.

**Inputs**:
- `scores_probas.csv` from `test` (candidate predictions)
- `scores_probas_p.csv` from `testRef` or same `test` (reference predictions)
- Ground truth (`y_test.csv`)

**Outputs**:
- `performance_results.json` — contains `model_is_better` boolean + all metrics
- `metricas.csv` — comparative table

**Key pattern**:
```python
from mlops_utils_package.metrics_utils import MetricsCalculator

calc = MetricsCalculator(y_true=y, y_score=scores, y_pred=preds, data=df, target="target", target_score="score")
metrics = calc.calculate_metrics("classification", metrics_list)
calc.store_metrics_dynamodb(metrics=metrics, timestamp=execution_date)
```

**decision_function**: Custom logic that sets `model_is_better`. This is the DS's business logic.

### report (`repor`)

**Purpose**: Register in MLflow, auto-deploy if policy allows, Slack notification.

**Inputs**: `performance_results.json` + `metricas.csv` from `perfo`

**Pattern**:
```python
from mlops_utils_package import (
    TrainingContext, RedeployPolicy, DeploymentStrategy,
    training_results_manager, safe_load_json, safe_load_csv,
)

performance_results = safe_load_json(os.path.join(performance_path, "performance_results.json"))
metricas = safe_load_csv(os.path.join(performance_path, "metricas.csv"))
model_is_better = performance_results.get('model_is_better', False)

context = TrainingContext(
    project_id=os.getenv("PROJECT_NAME"),
    model_is_better=model_is_better,
    metrics_df=metricas,
)
policy = RedeployPolicy(auto_redeploy=False, deploy_target="pipelines")
training_results_manager(context, policy)
```

**RedeployPolicy options**:
- `deploy_target`: `"pipelines"` (batch) or `"endpoint"` (realtime)
- `auto_redeploy`: `True` to auto-create PR on model_is_better
- Auto-deploy PR branch: `mlops/auto-model-update-{model_name}-v{version}-{timestamp}`

**DeploymentStrategy** (for endpoints only):
- `DeploymentStrategy.prod_only()` — update production directly
- `DeploymentStrategy.shadow_test()` — new model as shadow
- `DeploymentStrategy.ab_test(test_weight=10)` — A/B traffic split
- `DeploymentStrategy.custom({...})` — manual variant config

## Config.yml example (production — simplified architecture)

```yaml
DAG-1:
  global_variables:
    ATHENA_REGION: "us-east-1"
    ATHENA_CATALOG: "AwsDataCatalogLake"
    NOMBRE_PROYECTO: "<project>"
    S3_STAGING_DIR: "s3://<athena-bucket>/athena/project/staging/{}/"
    S3_DATASETS_PATH: "s3://<prod-bucket>/ml-projects/project/persistencia/v1.0/{}/datasets/"
    S3_MODEL_PATH: "s3://<prod-bucket>/ml-projects/project/persistencia/v1.0/{}/models/"
    OUTPUT_PATH_LOCAL: "/opt/ml/processing/output/"
    INPUT_PATH_LOCAL: "/opt/ml/processing/input/"
    CONFIG_CODE_PATH_LOCAL: "/opt/ml/processing/input/config/"
    FEATURES_FILE: "features_seleccionadas.csv"
    MODEL_OUTPUT_FILE: "model.joblib"
    TARGET_COLUMN: "target"
    ID_COLUMN: "cod_persona"
    SLACK_CHANNEL: "channel"
    PIPELINE_TYPE: "training"
  default_args:
    pipeline: "training"
    description: "Pipeline de entrenamiento"
  schedule_interval: "0 7 1 * *"
  retries: 3
  retry_delay_sec: 86400
  mlflow_models:
    - ['model-name', 1]
  docker_image_tag: latest
  tasks:
    inges:
      task_variables:
        S3_DATASETS_PATH: ".../{}/inges/"
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.large"
        execution_code: "ingesta_entrenamiento.py"
        processing_inputs:
          - ["code", "ingesta_entrenamiento.py"]
          - ["config", "config_ingesta_entrenamiento.py"]
          - ["querys", "querys/"]
        import_objects_from: ""
    prepr:
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.large"
        execution_code: "preprocessing.py"
        processing_inputs:
          - ["code", "preprocessing.py"]
          - ["config", "config_preprocessing.py"]
          - ["features_seleccionadas", "features_seleccionadas.csv"]
        import_objects_from:
          - "inges"
      dependencies:
        - "inges"
    split:
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.large"
        execution_code: "splitting_entrenamiento.py"
        processing_inputs:
          - ["code", "splitting_entrenamiento.py"]
          - ["config", "config_splitting.py"]
        import_objects_from:
          - "prepr"
      dependencies:
        - "prepr"
    train:
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.2xlarge"
        execution_code: "training.py"
        processing_inputs:
          - ["code", "training.py"]
          - ["config", "config_training.py"]
          - ["features_seleccionadas", "features_seleccionadas.csv"]
        import_objects_from:
          - "split"
          - "prepr"
      dependencies:
        - "split"
    test:
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.xlarge"
        execution_code: "test.py"
        processing_inputs:
          - ["code", "test.py"]
          - ["config", "config_test.py"]
          - ["artifacts", "artifacts"]
        import_objects_from:
          - "train"
          - "prepr"
      dependencies:
        - "train"
    perfo:
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.large"
        execution_code: "performance.py"
        processing_inputs:
          - ["code", "performance.py"]
          - ["config", "config_performance.py"]
        import_objects_from:
          - "test"
      dependencies:
        - "test"
    repor:
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.large"
        execution_code: "report.py"
        processing_inputs:
          - ["code", "report.py"]
          - ["config", "config_report.py"]
        import_objects_from:
          - "perfo"
      dependencies:
        - "perfo"
```

## Debugging patterns

### Bulk column discovery (COLUMN_NOT_FOUND errors)

Do NOT probe columns one at a time. Pattern:
1. `SELECT * FROM table LIMIT 1` × all candidate tables
2. Build `col → table` dict: `{c: tname for tname, df in results for c in df.columns}`
3. Cross-reference required-columns list at once

When using `information_schema.columns` in Athena, use **lowercase** values.

### Documentation vs config.yml

When project documentation or the local constitution disagrees with `config.yml`, treat **`config.yml` + deployed behavior** as source of truth. Confirm the persisted version prefix actually present in S3 (e.g. `v1.0` vs `v2.0`) with the read-only persistence explorer before reasoning about paths.

## MetricsCalculator — available metrics

### Classification
`auc_roc`, `auc_pr`, `ks`, `gain_total`, `gain`, `lift`, `accuracy`, `precision`, `recall`, `f1_score`, `fbeta_score`, `logloss`, `sl_distance`, `brier_reliability`

### Regression
`rmse`, `mae`, `mape`

### Clustering
`silhouette_score`, `davies_bouldin_score`, `calinski_harabasz_score`

### Custom metrics
```python
custom_metric_config = {
    'metric_name': {
        'func': callable,
        'args': {'extra_param': value}
    }
}
```
Name must not collide with predefined metrics.
