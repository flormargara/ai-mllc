# Reference: inter-step file contracts

Load before implementing or modifying any pipeline step. Validate file-flow chain BEFORE writing code.

## How framework maps files between steps

```
Step A                                    Step B
───────────────────────                   ────────────────────────────────────
OUTPUT_PATH_LOCAL =                       import_objects_from: ["task_a"]
/opt/ml/processing/output/                → mounts at:
  file.parquet  ─────────────────────────►  /opt/ml/processing/input/task_a/
                                              file.parquet
```

- Every step writes to `OUTPUT_PATH_LOCAL` = `/opt/ml/processing/output/`
- `import_objects_from: ["task_name"]` mounts that output at `/opt/ml/processing/input/{task_name}/`
- Consumer path: `Path(INPUT_PATH_LOCAL) / "task_name" / "filename"`
- **Names must match exactly** — no compile-time check; mismatches = silent runtime errors

## Multi-parent imports

```yaml
train:
  import_objects_from:
    - "split"
    - "prepr"
```

Both mount as separate subdirs:
```python
INPUT_DIR_SPLIT = Path(os.getenv('INPUT_PATH_LOCAL')) / 'split/'
INPUT_DIR_PREPR = Path(os.getenv('INPUT_PATH_LOCAL')) / 'prepr/'
```

Never merge parents under single path variable.

## Environment variables

| Variable | Value | Purpose |
|----------|-------|---------|
| `OUTPUT_PATH_LOCAL` | `/opt/ml/processing/output/` | Only valid write location |
| `INPUT_PATH_LOCAL` | `/opt/ml/processing/input/` | Base for upstream mounts |
| `CONFIG_CODE_PATH_LOCAL` | `/opt/ml/processing/input/config/` | Config modules |
| `HELPER_CODE_PATH_LOCAL` | `/opt/ml/processing/input/` | Legacy helper code |
| `{TASK_NAME}_PATH` | `/opt/ml/processing/input/{task_name}/` | Auto-generated per import |

## Validation checklist (before implementing any step)

- [ ] **Filename match**: producer writes == consumer reads (exact string, including date format)
- [ ] **Format match**: both agree on parquet/csv/joblib
- [ ] **`import_objects_from` complete**: every task whose output is READ is listed
- [ ] **`import_objects_from` minimal**: no extra tasks whose output is NOT read
- [ ] **No dead config symbols**: every imported symbol has real use in script
- [ ] **AUXILIARY_COLUMNS for passthrough**: not-ID, not-target, not-feature columns

## Filename conventions (standard patterns — adapt per project)

| Content | Pattern | Format |
|---------|---------|--------|
| Raw ingestion | `ingesta_entrenamiento_{YYYYMMDD}.parquet` | Parquet |
| Preprocessed dataset | `preprocesado_entrenamiento_{YYYYMMDD}.parquet` | Parquet |
| Train split | `train_{YYYYMMDD}.parquet` | Parquet |
| OOT splits | `oot_{YYYYMMDD}.parquet`, `X_oot.parquet`, `y_oot.parquet` | Parquet |
| Metrics | `metrics_{step}.csv`, `metricas.csv` | CSV |
| Model artifact | `{model_name}.joblib` | Joblib |
| Production artifact bundle | `model.tar.gz` | TAR.GZ |
| Features list | `features_seleccionadas.csv` | CSV |
| Predictions | `scores_probas.csv` | CSV |
| Performance results | `performance_results.json` | JSON |

`{YYYYMMDD}` from `EXECUTION_DATE` env var. Projects may use different names — always match actual producer output.

## Pre-implementation contract table (fill before coding)

| Step | Produces (filename + format) | `import_objects_from` | Consumer reads from |
|------|------------------------------|-----------------------|--------------------|
| inges | `ingesta_entrenamiento_{DATE}.parquet` | — | — |
| prepr | `preprocesado_{DATE}.parquet` | `["inges"]` | `INPUT_PATH/inges/ingesta_...` |
| split | `train_{DATE}.parquet`, `oot_{DATE}.parquet` | `["prepr"]` | `INPUT_PATH/prepr/preprocesado_...` |
| train | `model.joblib`, `scores_probas.csv` | `["split", "prepr"]` | `INPUT_PATH/split/train_...` |
| test | `scores_probas.csv`, `scores_probas_p.csv` | `["train", "prepr"]` | `INPUT_PATH/train/model.joblib` |
| perfo | `performance_results.json`, `metricas.csv` | `["test"]` | `INPUT_PATH/test/scores_...` |
| repor | (no output files) | `["perfo"]` | `INPUT_PATH/perfo/performance_results.json` |

**Adapt to actual project** — task names, filenames, and dependencies vary.

## Common failure modes

| Failure | Symptom | Root cause |
|---------|---------|------------|
| Wrong task name in `import_objects_from` | `FileNotFoundError` | Task name typo; directory never mounted |
| Producer `name_A.parquet`, consumer reads `name_B.parquet` | `FileNotFoundError` | Rename propagated one side only |
| Extra tasks in `import_objects_from` | Silent IO waste | Copy-paste without trimming |
| Dead config symbol | Confuses future editors | Symbol removed from script, kept in config |
