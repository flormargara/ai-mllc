# Reference: classifiers and inbound ingestion

Load when implementing a step that writes to the data lake via classifier (`send_to_lake`, `sendToLake`).

## What a classifier is

A **classifier** is a DreamCore ingestion rule that defines how a CSV deposited at the inbound S3 prefix gets ingested into a target Athena table. Created by DS/MLOps team in DreamCore UI.

## DreamCore configuration

Access: the DreamCore login URL (stable project context: take it from the local constitution; it requires VPN).

### Classifier settings

| Field | Description |
|-------|-------------|
| Type | Batch |
| Layer | Inbound |
| Company | the company code from the local constitution |
| Application | apps |
| Interface | Classifier name (e.g. `pr-next-best-offer`) |
| Prefix | Filename prefix. Combined with date format = expected filename |
| Date format | YYYYMMDD |
| Extension | csv |
| Technical AWS Role | DataScientist |
| Table | `apps.table_name` (schema.table) |
| Write mode | `overwrite` (recommended) or `append` |
| Write format | parquet |
| Read format | delimited |
| Delimiter | `,` (default pandas separator) |
| Header | ON if CSV has header, OFF otherwise |

### Column configuration
- **All columns must be set as strings** in DreamCore
- Column order must match CSV column order exactly

### Extra columns (partition)
- Name: `partition_date`
- Type: string
- Value: `${partition_date}`
- Partition column: ON

**partition_date** is NOT a CSV column — generated automatically from filename date portion.

## Inbound S3 paths

| Environment | Path |
|---|---|
| Dev | `s3://<dev-bucket>/ml-projects/mock-inbound/` |
| Prod | `s3://<inbound-bucket>/inbound/` |

## send_to_lake usage

```python
from mlops_utils_package.mlops_utils import send_to_lake

send_to_lake(
    file_name=f"CLASSIFIER-NAME-{fecha}.csv",  # must match DreamCore prefix + date format
    df=df,
    company_name="pr",
    include_header=True,
)
```

`send_to_lake` resolves correct S3 path based on `ENV`. The `file_name` must match classifier's configured pattern **exactly**.

## Dev vs prod behavior

- **Dev**: `send_to_lake` writes CSV to mock S3. Classifier does NOT fire. Data lake not impacted.
- **Prod**: Classifier picks up file from inbound and ingests into real Athena table.

Dev testing of classifier-dependent steps requires mocked Athena tables or separate validation strategy.

## Use cases in ML pipelines

### Training universe ingestion (write-then-read in same step)

1. Write CSV → `send_to_lake(file_name, df, company_name)`
2. CSV includes `run_id` column for isolation
3. Poll: `esperar_particion_consultable(partition_column, partition_value=run_id)`
4. Run feature query filtered by `run_id`

Config variables needed:
```yaml
task_variables:
  S3_URI_INGESTA_UNIVERSO_ENTRENAMIENTO: "s3://<inbound-bucket>/inbound/apps/classifier-name/CLASSIFIER-NAME-{}.csv"
  INBOUND_DATABASE_WAIT: "apps"
  INBOUND_TABLE_WAIT: "table_name"
  INBOUND_PARTITION_COLUMN_WAIT: "run_id"
```

### Inference predictions (sendToLake step)

1. Read `.out` from BatchTransform
2. Write: `send_to_lake(f'{classifier}_{fecha}.csv', df, company_name)`
3. No wait needed — pipeline doesn't read back

## Prerequisites checklist

- [ ] Classifier exists and is active in DreamCore
- [ ] `file_name` in `send_to_lake` exactly matches classifier's prefix + date format
- [ ] Column names in DataFrame match classifier's column mapping
- [ ] Column ORDER matches classifier configuration
- [ ] Write mode understood (overwrite vs append)
- [ ] For write-then-read: wait variables configured (`INBOUND_TABLE_WAIT`, etc.)
- [ ] Dev strategy confirmed (real classifier doesn't fire in dev)

## NEVER

- Assume classifier exists — confirm in DreamCore first
- Change `file_name` without updating DreamCore config (classifier silently stops)
- Use Athena DML (`INSERT INTO`) as alternative to classifier
- Include `partition_date` as a CSV column (DreamCore generates it from filename)
