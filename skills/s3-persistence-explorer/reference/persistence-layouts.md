# Reference: persistence layouts and conventions

The map of where SageMaker MLOps pipelines drop their artifacts in S3, and how the
layout varies across projects. Read this to know **what to look for** before you dig.
Nothing here is guaranteed for every project -- treat it as the set of shapes you will
meet, and always confirm by listing the project first (`aws s3 ls .../ml-projects/<project>/`).

The *canonical intended* convention -- how a well-formed pipeline is meant to author its
paths -- is `.../persistencia/{version}/{run_id}/{concern}/`, documented in the
`sagemaker-mlops-pipeline` skill's `reference-s3-layout.md`. That skill owns the
prescriptive spec; this reference is descriptive -- it catalogs how live projects actually
deviate from it (bare `{run_id}` with no version folder, ad-hoc named folders, config
drift). When the two disagree, the deviation *is* the finding.

## Environments and buckets

| Environment | Bucket | Notes |
|-------------|--------|-------|
| Production (`prod`) | `pr-ueno-prod-sagemaker` | Real prod pipeline runs |
| Development (`dev`) | `pr-ueno-exp-sagemaker` | Dev/experimental runs; same layout, mirrored |
| Athena staging | `pr-ueno-athena-workspace` | Query result scratch, keyed by run_id |
| Inbound (prod) | `dp-prod-inbound` | Source data (classifier CSVs) feeding ingestion |

Everything a project owns lives under `s3://<bucket>/ml-projects/<project>/`.
A problem seen in prod is investigated in `prod`; use `dev` to see how the same code
behaved before it was promoted.

## Top-level layout of a project

`ml-projects/<project>/` usually contains a subset of:

| Prefix | Holds | Why it matters to an investigation |
|--------|-------|------------------------------------|
| `persistencia/` | Per-run outputs (datasets, models, predictions) | The timeline you excavate; not every project has it |
| `artifacts/` | The **current production** `model.tar.gz` + `training_data/` (+ `production/`) | The reference baseline monitoring compares against |
| `pipelines/config.yml` | The **deployed** config | Diff against the repo to catch config drift |
| `training_pipeline/` `inference_pipeline/` `monitoring_pipeline/` | Uploaded **step code** (subfolders per task) | The code that produced the runs, not data |
| `custom_pipeline/` | Non-standard DAG outputs | Projects that don't fit the 3-DAG mold |
| `shared/` | Shared step helpers (newer projects) | Legacy projects use per-step `utils/` instead |

Not universal: some projects have no `persistencia/` at all; some are `custom_pipeline/`
only; variants like `monitoring_meta/` exist. Confirm, don't assume.

## Run-id schemes inside `persistencia/`

The single most important variable. A project may even mix schemes over its lifetime.

### 1. Framework default -- `<counter>-<YYYYMMDDHHMM>`

The team framework's native run_id: an Airflow/MWAA run counter, a dash, and a
minute-precision timestamp. A leading `m` marks a **monitoring**-DAG run.

```
3-202604011408      # training or inference run #3, 2026-04-01 14:08
m9-202605041900     # monitoring run #9,          2026-05-04 19:00
```

The counter distinguishes DAG runs; it does **not** tell training from inference (both
are bare-numeric). Only the `m` prefix is reliable, and it means monitoring.

### 2. Versioned + date -- `vX.Y/<run_id>`

Config-driven projects nest runs under a version folder, with a date-like run_id:

```
persistencia/v2.0/20260701/    # version v2.0, run of 2026-07-01
```

`persistencia/` then holds `vX.Y/` folders as siblings of any scheme-1 runs. To list
these you must list inside the version folder (`aws s3 ls .../persistencia/v2.0/`).

### 3. Ad-hoc named -- `<name>/<date>/`

Hand-rolled persistence a modeller added outside the framework. Named by purpose, then
partitioned by date:

```
persistencia/inference-out-hist/2025-05-12/ds-2025-05-12.csv.out
persistencia/join-hist/2025-05-12/...
```

These hold exactly the "how did it look on date X" history that regressions need. They
are invisible to config resolution -- find them by grepping a recursive listing.

## Layout *inside* a run

Two shapes (a recursive `aws s3 ls --recursive` reveals which):

### Flat dump

All step outputs land together in the run folder. Common for scheme-1 runs.

```
3-202604011408/
  X_train.parquet  X_val.parquet  X_oot.parquet
  y_oot.parquet    y_pred_oot.parquet
  ids_*.parquet    features_seleccionadas.csv
  model.tar.gz
```

File format varies by project (`.parquet` vs `.csv`).

### Nested by concern

`task_variables` in `config.yml` route each step to its own subfolder. Common for
versioned (scheme-2) runs.

```
v2.0/20260701/
  datasets/     ingesta_*.parquet, preprocesado_*.parquet, train_*, validacion_*, oot_*
  models/       X_train/X_val/X_oot, y_*, *.joblib, transformer.pkl, model.tar.gz
  tests/        predictions_*.csv, metrics_performance.csv, decision_report.json
  predictions/  (inference DAG) the scored output
```

The concern folders map to `config.yml` variables: `S3_DATASETS_PATH` -> `datasets/`,
`S3_MODEL_PATH` -> `models/`, `S3_TEST_PATH` -> `tests/`, `S3_PREDICTIONS_PATH` ->
`predictions/`, plus per-task overrides (`inges/`, `prepr/`, `split/`, ...).

## The production baseline (`artifacts/`)

```
artifacts/
  model.tar.gz              # currently deployed model
  training_data/            # the data that trained the deployed model
  production/               # sometimes a versioned copy, e.g. production/m2/{model.tar.gz,training_data/}
```

This is the baseline monitoring drift/performance measures against. When a monitoring
alert fires, the first question is whether `artifacts/` points at the data that actually
trained the live model, or at a stale/phantom baseline.

## Config drift -- deployed vs repo

`ml-projects/<project>/pipelines/config.yml` is what is **deployed**; the repo's
`pipelines/config.yml` is what is **committed**. They can diverge. A config that still
names `v1.0/{}` while runs are being written under `v2.0/<date>/` is exactly the kind of
mismatch that sends monitoring to the wrong paths. Read the deployed and repo configs and
compare (see the config-drift recipe in `s3-recipes.md`).

## Where common artifacts live -- quick index

| You need... | Look in |
|-------------|---------|
| A past **model** (`.joblib` / `model.tar.gz`) | run folder (flat) or `<run>/models/` (nested); `artifacts/` for the live one |
| A **training dataset** as it was for a run | `<run>/datasets/` or the flat run root |
| A **prediction dataset** | `<run>/predictions/` (inference) or `<run>/tests/predictions_*.csv`; ad-hoc `*-out-hist/` |
| The **monitoring baseline** | `artifacts/training_data/` (or `artifacts/production/.../training_data/`) |
| Metrics / decision of a run | `<run>/tests/metrics_performance.csv`, `decision_report.json` |
| What paths a run *should* have used | read `config.yml` and substitute the run_id into `{}` (see `s3-recipes.md`) |
