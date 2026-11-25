# Reference: S3 layout and path conventions

Load when editing S3 paths in `global_variables`, `task_variables`, or scripts.

## Buckets

Bucket names are stable project context: take them from the local constitution (shown here as `<...>` placeholders). If one is missing, ask the Data Scientist once, and leave the answer in the deploy result.

| Environment | Bucket | Purpose |
|-------------|--------|---------|
| Development | `<dev-bucket>` | Pipeline artifacts, datasets, models |
| Production | `<prod-bucket>` | Pipeline artifacts, datasets, models |
| Inbound (dev) | `<dev-bucket>` | Mock inbound for classifiers |
| Inbound (prod) | `<inbound-bucket>` | Real inbound for classifiers |
| Athena staging | `<athena-bucket>` | Query result caching |

## Standard S3 path structure

```
s3://{bucket}/ml-projects/{project_name}/persistencia/{version}/{run_id}/{task_or_concern}/
```

Example:
```
s3://<prod-bucket>/ml-projects/<project>/persistencia/v1.0/{}/inges/
```

The `{}` placeholder gets replaced by the execution `run_id` at runtime.

## Typical variable roles

| Variable | Purpose | Example |
|----------|---------|---------|
| `S3_STAGING_DIR` | Athena scratch/results | `s3://<athena-bucket>/athena/project/staging/{}/` |
| `S3_DATASETS_PATH` | Per-task dataset persistence | `.../{}/datasets/` (overridden per task) |
| `S3_MODEL_PATH` | Training model output | `.../{}/models/` |
| `S3_TEST_PATH` | Evaluation outputs | `.../{}/tests/` |
| `S3_PREDICTIONS_PATH` | Inference outputs | `.../{}/predictions/` |
| `S3_PERSISTENCIA_BASE_PATH` | Monitoring base path | `s3://bucket/ml-projects/project/persistencia/v1.0/` |

## Placeholder rules

- `{}` in path strings gets replaced by `run_id` (execution identifier)
- Count braces: mismatched count causes subtle production failures
- Ensure same `execution_date` semantics across path constructions

## Per-task S3 overrides

Common pattern: `global_variables` defines base, `task_variables` overrides with task-specific suffix:

```yaml
global_variables:
  S3_DATASETS_PATH: "s3://bucket/ml-projects/project/persistencia/v1.0/{}/datasets/"

tasks:
  inges:
    task_variables:
      S3_DATASETS_PATH: "s3://bucket/ml-projects/project/persistencia/v1.0/{}/inges/"
  prepr:
    task_variables:
      S3_DATASETS_PATH: "s3://bucket/ml-projects/project/persistencia/v1.0/{}/prepr/"
```

## Inbound paths (classifiers)

| Environment | Path |
|-------------|------|
| Dev | `s3://<dev-bucket>/ml-projects/mock-inbound/` |
| Prod | `s3://<inbound-bucket>/inbound/` |

`send_to_lake()` resolves correct path based on `ENV` variable.

## Validation checklist

- [ ] Every `task_variables` S3 URI that shares a root is consistent with `global_variables`
- [ ] Inference and monitoring DAGs reference same model version policy (`mlflow_models`)
- [ ] Monitoring reads from paths where inference/training actually wrote — verify against the real S3 state with the **s3-persistence-explorer** skill, don't assume from config
- [ ] `{}` placeholders count matches expected substitution params
- [ ] Dev bucket (`<dev-bucket>`) never appears in prod DAG config
- [ ] Every bucket name comes from the local constitution or from the Data Scientist, never invented

## After edits

Summarize for user: **what path changed, which environment, which DAG/task** — before merge.
