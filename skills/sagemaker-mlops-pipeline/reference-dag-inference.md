# Reference: inference pipeline (DAG-2)

Load when implementing, modifying, or debugging any inference pipeline step.

## Architecture

```
inges → prepr → prepI → infer (BatchTransform) → sendL
```

| Step | Operator | Purpose |
|------|----------|---------|
| `inges` | SageMakerProcessingOperator | Extract scoring universe from Athena |
| `prepr` | SageMakerProcessingOperator | Align features with production model artifacts |
| `prepI` | SageMakerProcessingOperator | Convert parquet → no-header CSV for BatchTransform |
| `infer` | SageMakerTransformOperator | Score with ECR model image |
| `sendL` | SageMakerProcessingOperator | Write predictions to data lake |

## Folder structure

```
pipelines/inference_pipeline/
├── inges/
│   ├── ingestion.py
│   ├── config_ingestion.py
│   └── querys/
├── prepr/
│   ├── preprocessing.py
│   ├── config_preprocessing.py
│   └── features_seleccionadas.csv
├── prepI/
│   ├── prepareInference.py
│   └── config_prepareInference.py
├── infer/
│   └── docker/
│       ├── Dockerfile
│       ├── requirements.txt
│       └── model/
│           ├── predictor.py
│           ├── predictor_config.py
│           └── serve
└── sendL/
    ├── sendToLake.py
    └── config_sendToLake.py
```

## Step contracts

### ingestion (`inges`)

**Purpose**: Recopile scoring universe from Athena.

**Pattern**:
```python
from mlops_utils_package.mlops_utils import read_query_to_df
# or for inference-specific:
from mlops_utils_package.mlops_utils import load_inference

query = open(query_path).read()
query = query.format(fecha=execution_date)
df = read_query_to_df(query)
df.to_csv(os.path.join(output_path, "ingesta.csv"), index=False)
```

**`load_inference` pattern** (for tables with classifier):
```python
df = load_inference(query=sql_query, partition_date=execution_date)
# When classifier name differs from Athena table:
df = load_inference(query=sql_query, partition_date=execution_date,
    table_to_csv={"athena_table": "csv_name"})
```
Only `apps` schema tables supported for dev pandasql mock.

**Output**: CSV/parquet with scoring universe

### preprocessing (`prepr`)

**Purpose**: Apply production artifacts (imputer/scaler) to raw data.

**Pattern**:
```python
import tarfile, pickle

# Load production artifacts from MLflow via ArtifactLoader
artifacts_path = os.getenv("ARTIFACTS_PATH", "")
extract_dir = "/opt/ml/processing/extracted_artifacts"
os.makedirs(extract_dir, exist_ok=True)

with tarfile.open(os.path.join(artifacts_path, "model.tar.gz")) as tar:
    tar.extractall(path=extract_dir)

imputer = pickle.load(open(os.path.join(extract_dir, "<model_name>/imputer.pkl"), "rb"))
scaler = pickle.load(open(os.path.join(extract_dir, "<model_name>/scaler.pkl"), "rb"))

# Apply transforms
df[feature_cols] = imputer.transform(df[feature_cols])
df[feature_cols] = scaler.transform(df[feature_cols])
```

**Inputs**: Raw data from `inges` + `artifacts` (mounted via `processing_inputs: ["artifacts", "artifacts"]`)

**Output**: `processed_data.parquet` or `processed_data.csv`

**Critical**: `["artifacts", "artifacts"]` in `processing_inputs` triggers automatic MLflow artifact download. Framework resolves path to production model's `model.tar.gz`.

### prepareInference (`prepI`)

**Purpose**: Convert preprocessed parquet → no-header CSV matching predictor's exact column contract.

**Rules**:
- Output CSV: **no header, no index** (`df.to_csv(path, header=False, index=False)`)
- All ID columns cast to `str`; fill NaN IDs with `''` before cast
- Column order MUST match `predictor_config.py::COLUMN_NAMES` exactly

**Output**: `processed_data.csv` (no header)

### inference (`infer`) — BatchTransform

**Config** (in config.yml):
```yaml
infer:
  operator: SageMakerTransformOperator
  config:
    instance_type: "ml.m5.large"
    instance_count: 1
    import_objects_from: "prepI"
  dependencies:
    - "prepI"
```

No `execution_code`, no `processing_inputs` — framework handles everything.

**Output**: `processed_data.csv.out` (predictions from predictor.py)

### sendToLake (`sendL`)

**Purpose**: Read `.out` predictions, write to data lake via classifier.

**Pattern**:
```python
from mlops_utils_package.mlops_utils import send_to_lake

inference_path = os.getenv("INFERENCE_PATH", "")  # or "INFER_PATH" depending on task name
df_preds = pd.read_csv(os.path.join(inference_path, "processed_data.csv.out"), header=None)

# Assign column names from predictor output contract
df_preds.columns = ["col1", "col2", "score", ...]

send_to_lake(
    file_name=f"clasificador_nombre_{fecha}.csv",
    df=df_preds,
    company_name="pr",
    include_header=True,
)
```

**Dev**: writes to mock S3 only. **Prod**: writes to `<inbound-bucket>/inbound/`.

## Docker — Batch Transform predictor

### Structure
```
infer/docker/
├── Dockerfile
├── requirements.txt
└── model/
    ├── predictor.py          # FastAPI: GET /ping + POST /invocations
    ├── predictor_config.py   # COLUMN_NAMES, COLUMN_DTYPES, ID_COLUMNS, MODEL_FILENAME
    └── serve                 # exec uvicorn predictor:app --host 0.0.0.0 --port 8080
```

### predictor_config.py

```python
COLUMN_NAMES = ('col1', 'col2', 'col3', ...)     # exact order from prepI output
COLUMN_DTYPES = ('str', 'float64', 'float64', ...)  # parallel tuple
ID_COLUMNS = ['col1', 'col2']
MODEL_FILENAME = 'model.joblib'
FEATURES_FILENAME = 'features_seleccionadas.csv'
```

### predictor.py pattern

```python
import os, io, joblib
import pandas as pd
from fastapi import FastAPI, Response, status, Request

app = FastAPI()
model_path = os.environ["MODEL_PATH"]  # /opt/ml/model

class ScoringService:
    model = None

    @classmethod
    def get_model(cls):
        if cls.model is None:
            cls.model = joblib.load(os.path.join(model_path, "<registered_name>/model.joblib"))
        return cls.model

    @classmethod
    def predict(cls, x):
        return cls.get_model().predict(x)

@app.get("/ping")
def ping():
    return Response(status_code=status.HTTP_200_OK if ScoringService.get_model() else status.HTTP_404_NOT_FOUND)

@app.post("/invocations", status_code=status.HTTP_200_OK)
async def transformation(request: Request):
    input_csv = (await request.body()).decode("utf-8")
    df = pd.read_csv(io.StringIO(input_csv), header=None)
    # Assign column names from config
    predictions = ScoringService.predict(df[feature_cols])
    out = io.StringIO()
    pd.DataFrame({"results": predictions}).to_csv(out, header=False, index=False)
    return Response(content=out.getvalue(), media_type="text/csv")
```

### Dockerfile

```dockerfile
# <base-image>: the base image URI from the local constitution
FROM <base-image>
ENV PATH="/opt/program:${PATH}"
ENV MODEL_PATH="/opt/ml/model"
WORKDIR /opt/program
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY ./model /opt/program
RUN chmod +x serve
EXPOSE 8080
ENTRYPOINT ["./serve"]
```

Model artifacts mounted at `MODEL_PATH=/opt/ml/model`. Subfolder inside matches MLflow registered model name.

## Inter-step format

Processing steps use **parquet** between them. Only `prepI` outputs no-header CSV for BatchTransform.

## Shadow / A-B testing

Multiple `SageMakerTransformOperator` tasks with different `mlflow_models` and `deployment_type`:

```yaml
inference:
  operator: SageMakerTransformOperator
  mlflow_models:
    - ['model_champion', 5]
  deployment_type: 'production'
  config:
    instance_type: "ml.m5.large"
    instance_count: 1
    import_objects_from: "prepI"
  dependencies:
    - "prepI"

inferenceShadow:
  operator: SageMakerTransformOperator
  mlflow_models:
    - ['model_challenger', 2]
  deployment_type: 'shadow'
  config:
    instance_type: "ml.m5.large"
    instance_count: 1
    import_objects_from: "prepI"
  dependencies:
    - "prepI"
```

**Rules**:
- `mlflow_models` at TASK level (not DAG level) when multiple models
- Exactly one `deployment_type: 'production'`
- No duplicate deployment types
- `sendL` imports from BOTH inference tasks

**Merging results**:
```python
from mlops_utils_package.mlops_utils import merge_inference_results

df_final = merge_inference_results(
    variants_data={'production': df_prod, 'shadow': df_shadow}
)
```

## Config.yml example (production)

```yaml
DAG-2:
  global_variables:
    ATHENA_REGION: "us-east-1"
    ATHENA_CATALOG: "AwsDataCatalogLake"
    NOMBRE_PROYECTO: "project-name"
    S3_STAGING_DIR: "s3://<athena-bucket>/athena/project/staging/{}/"
    S3_DATASETS_PATH: "s3://<prod-bucket>/ml-projects/project/persistencia/v1.0/{}/datasets/"
    S3_PREDICTIONS_PATH: "s3://<prod-bucket>/ml-projects/project/persistencia/v1.0/{}/predictions/"
    OUTPUT_PATH_LOCAL: "/opt/ml/processing/output/"
    INPUT_PATH_LOCAL: "/opt/ml/processing/input/"
    CONFIG_CODE_PATH_LOCAL: "/opt/ml/processing/input/config/"
    FEATURES_FILE: "features_seleccionadas.csv"
    MODEL_OUTPUT_FILE: "model.joblib"
    OUTPUT_FILENAME: "scoring-project-{}.csv"
    SLACK_CHANNEL: "channel"
    PIPELINE_TYPE: "inference"
  default_args:
    pipeline: "inference"
    description: "Pipeline de inferencia"
    prediction_type: "clasificacion binaria"
  schedule_interval: "0 7 5 * *"
  retries: 3
  retry_delay_sec: 86400
  mlflow_models:
    - ['model-name', 1]
  docker_image_tag: latest
  tasks:
    inges:
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.large"
        execution_code: "ingestion.py"
        processing_inputs:
          - ["code", "ingestion.py"]
          - ["config", "config_ingestion.py"]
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
    prepI:
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.large"
        execution_code: "prepareInference.py"
        processing_inputs:
          - ["code", "prepareInference.py"]
          - ["config", "config_prepareInference.py"]
        import_objects_from:
          - "prepr"
      dependencies:
        - "prepr"
    infer:
      operator: SageMakerTransformOperator
      config:
        instance_type: "ml.m5.large"
        instance_count: 1
        import_objects_from: "prepI"
      dependencies:
        - "prepI"
    sendL:
      operator: SageMakerProcessingOperator
      config:
        instance_type: "ml.m5.large"
        execution_code: "sendToLake.py"
        processing_inputs:
          - ["code", "sendToLake.py"]
          - ["config", "config_sendToLake.py"]
        import_objects_from:
          - "infer"
      dependencies:
        - "infer"
```

## Multiple inference pipelines (pipeline_id)

When same repo needs multiple inference DAGs:
- Add `pipeline_id: "modelob"` in `default_args` (lowercase + numbers only, max 20 chars)
- Scripts live under `inference_pipeline/modelob/ingestion/...`
- DAG name becomes `{project}-inference_modelob`
