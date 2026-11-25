# Reference: testing strategy

Load when writing or reviewing tests.

## Two meanings of "test"

1. **DAG task `test`** — model evaluation on holdout/OOT; part of production orchestration
2. **Automated software tests** — pytest, contract tests, CI checks

## Recommended test layers

### Config validation (CI)

Framework provides a `config.yml` validator that runs in CI on every PR. If not available, use [reference-config-checklist.md](reference-config-checklist.md) manually.

### Unit tests (pytest)

- Target **pure functions**: metrics, date/path parsing, small data transforms
- Mock boto3/Athena — never require live AWS for unit tests
- Mock env vars (`INPUT_PATH_LOCAL`, etc.) for config module testing

### Data contract tests

- Define minimal parquet/CSV fixtures with required columns for each handoff
- Assert schema (dtypes, non-null keys) between consecutive steps
- Verify filename patterns match between producer and consumer

### SQL validation

- Static parse checks in CI if feasible
- Integration tests against Athena only in controlled environments

### Artifact smoke tests

After training packaging logic changes:
- Assert tarball contains expected member paths (`model.joblib`, `imputer.pkl`, etc.)
- Verify structure matches what inference extraction expects

### End-to-end

- Optional manual or scheduled dry-run in lab account
- Use Airflow's selective step execution in dev environment
- Out of scope for unit tests

## File organization

```
tests/
├── test_utils.py
├── test_config.py
├── fixtures/
│   ├── sample_ingesta.parquet
│   └── sample_preprocessed.parquet
└── conftest.py
```

Use `tests/` or `test_*.py` at repo level. Avoid confusing package name `test` with DAG task folder `training_pipeline/test/`.

## Running tests

```bash
# Unit tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=pipelines --cov-report=term-missing
```
