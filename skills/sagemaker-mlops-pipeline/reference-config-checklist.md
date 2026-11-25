# Reference: config.yml DSL

Load when editing or creating any `config.yml` task. config.yml is a **framework DSL**, not generic Airflow. Only keys documented here are valid.

## Top-level structure

```yaml
default:
  default_args:
    owner: "MLOps"
    project_name: "pr-project-name"
    user: 'email@itti.digital'
    squad: 'Personalization and Relevance'
    tribu: 'Central Data'
    sub_squad: 'scoring'

notifications:
  mails: ["email1@itti.digital", "email2@itti.digital"]
  channels: ["pr-project-alerts"]    # must start with pr- or mlops-
  send_email: ["inference"]          # optional: True/False or list of pipeline names

DAG-1:
  ...
DAG-2:
  ...
DAG-3:
  ...
```

## `default` block

| Key | Required | Description |
|-----|----------|-------------|
| `owner` | Yes | Team owning pipeline |
| `project_name` | Yes | Project identifier |
| `user` | Yes | Referent email |
| `squad` | Yes | Organization squad |
| `tribu` | Yes | Organization tribe |
| `sub_squad` | Yes | Sub-team |
| `retries` | No | Default retries for all DAGs (0 if omitted) |
| `retry_delay_sec` | No | Seconds between retries (0 if omitted) |

## `notifications` block

| Key | Required | Description |
|-----|----------|-------------|
| `mails` | Yes | List of notification emails |
| `channels` | Yes | Slack channels (must start with `pr-` or `mlops-`) |
| `send_email` | No | `True`/`False` or list of pipeline names to email on |

## Per-DAG keys

| Key | Required | Type | Description |
|-----|----------|------|-------------|
| `global_variables` | No | Dict | Env vars shared by all tasks in DAG |
| `default_args.pipeline` | Yes | String | `training`, `inference`, `monitoring`, `sre_monitoring`, `custom` |
| `default_args.description` | Yes | String | Brief DAG description |
| `default_args.pipeline_id` | No | String | Multi-pipeline identifier (lowercase+numbers, max 20 chars) |
| `default_args.continues_from_previous` | No | Bool | Only with pipeline_id. Marks continuation of base pipeline |
| `default_args.prediction_type` | No | String | For inference DAGs |
| `schedule_interval` | No | String | Cron expression. Dev ignores it (manual only) |
| `retries` | No | Int | Override default retries |
| `retry_delay_sec` | No | Int | Override default retry delay |
| `mlflow_models` | No* | List | `[['model_name', version_int]]`. *Required if DAG has TransformOperator |
| `docker_image_tag` | No | String | ECR tag policy. Use `'latest'` recommended |
| `tasks` | Yes | Dict | Task definitions |

## Per-task keys

| Key | Required | Type | Description |
|-----|----------|------|-------------|
| `operator` | Yes | String | `SageMakerProcessingOperator` or `SageMakerTransformOperator` |
| `task_variables` | No | Dict | Task-specific env var overrides |
| `dependencies` | No | List | Upstream task names (must exist as keys in same DAG) |
| `deployment_type` | No | String | `'production'`, `'shadow'`, `'test'`. Only for TransformOperator |
| `mlflow_models` | No | List | Task-level model override (for multi-model inference) |

### `config` sub-keys for SageMakerProcessingOperator

| Key | Required | Description |
|-----|----------|-------------|
| `instance_type` | Yes | AWS instance (e.g. `ml.t3.medium`, `ml.m5.large`, `ml.m5.xlarge`) |
| `execution_code` | Yes | Entry script filename |
| `processing_inputs` | Yes | List of `["logical_name", "path_or_file"]` tuples |
| `import_objects_from` | No | String or list of upstream task names. `""` for first task |

### `config` sub-keys for SageMakerTransformOperator

| Key | Required | Description |
|-----|----------|-------------|
| `instance_type` | Yes | AWS instance |
| `instance_count` | No | Number of instances (default 1) |
| `import_objects_from` | Yes | Upstream task providing input data (string) |

## `processing_inputs` rules

Each element: `["directory_name", "file_or_folder"]`

- At least one must be `["code", "<execution_code_filename>"]`
- First element (directory name) must be **unique** within task
- To mount multiple files in one dir, point to a subfolder: `["querys", "querys/"]`
- Special: `["artifacts", "artifacts"]` triggers MLflow artifact download
- Special: `["config", "config_file.py"]` makes it available via `CONFIG_CODE_PATH_LOCAL`

## `import_objects_from` rules

- String `""` or omitted = no upstream (first task)
- String `"task_name"` = single upstream
- List `["task_a", "task_b"]` = multiple upstreams
- Each upstream's output mounts at `/opt/ml/processing/input/<task_name>/`
- Every task listed MUST exist as a key in `tasks`
- Only list tasks whose output you actually READ

## `mlflow_models` special cases

- Normal: `['registered_model_name', version_int]`
- Dev-only (run_id): `['run_id', 'hash_string']` — for testing unregistered models
- Changing version triggers model redeploy in CI

## Graph validation checklist

- [ ] Every `dependencies` entry exists as a task key
- [ ] No cycles in dependency graph
- [ ] First tasks have `import_objects_from: ""` or empty
- [ ] TransformOperator task references correct upstream for input data
- [ ] `mlflow_models` at DAG level for single model; at task level for multi-model
- [ ] No tab characters in YAML (spaces only)
- [ ] Unimplemented DAGs are fully commented out

## pipeline_id usage

When project has multiple pipelines of same type:

```yaml
DAG-4:
  default_args:
    pipeline: "training"
    pipeline_id: "modelob"    # lowercase+numbers, max 20, no dashes/underscores
    description: "Training modelo B"
```

Scripts then live under: `training_pipeline/modelob/ingestion/...`
DAG name: `{project}-training_modelob`

## Common patterns from production

### Classifier ingestion variables (training)
```yaml
task_variables:
  S3_URI_INGESTA_UNIVERSO_ENTRENAMIENTO: "s3://<inbound-bucket>/inbound/apps/classifier-name/CLASSIFIER-NAME-{}.csv"
  INBOUND_DATABASE_WAIT: "apps"
  INBOUND_TABLE_WAIT: "table_name"
  INBOUND_PARTITION_COLUMN_WAIT: "run_id"
```

### Per-task S3 path override
```yaml
task_variables:
  S3_DATASETS_PATH: "s3://bucket/ml-projects/project/persistencia/v1.0/{}/task_name/"
```

### Inference global variables
```yaml
global_variables:
  PIPELINE_TYPE: "inference"
  OUTPUT_FILENAME: "scoring-project-{}.csv"
  MODEL_NAME: "model_name"
```
