# Engines and configuration

The client (`assets/data_query.py`) reads its configuration from the environment. The project's local
constitution, in its Tooling section, says which values apply; this skill never invents them.

| Variable | Engine | Meaning |
|---|---|---|
| `DATA_ENGINE` | all | `duckdb` (default) or `sqlalchemy` |
| `DATA_DUCKDB_PATH` | duckdb | Database file, opened read-only. Unset: an in-memory database |
| `DATA_SETUP_SQL` | duckdb | Project-owned `.sql` run before each query, to name sources as views |
| `DATA_URL` | sqlalchemy | Connection URL; the driver must be installed. Never printed in full |

## DuckDB over files (default)

For data delivered as files (CSV, parquet, JSON), no server is needed. Files are queried by path:

```sql
SELECT status, count(*) AS n FROM 'data/raw/orders.csv' GROUP BY status
```

When the same files are used often, the project names them once in a setup file and points
`DATA_SETUP_SQL` to it:

```sql
CREATE VIEW orders AS SELECT * FROM 'data/raw/orders/*.parquet';
CREATE VIEW customers AS SELECT * FROM read_csv('data/raw/customers.csv', header = true);
```

The setup file is project configuration, so it may create views; the analytical statements still pass
the read-only check. Paths are relative to the directory the CLI runs from, normally the project root.

## A database through SQLAlchemy

For Postgres, BigQuery, Snowflake, Databricks, or any database with a SQLAlchemy dialect:

```bash
export DATA_ENGINE=sqlalchemy
export DATA_URL='postgresql+psycopg://user@host/db'   # credentials from the environment, never in files
```

Install `sqlalchemy` and the dialect's driver in the project's environment. Use a read-only role when
the database offers one: the read-only check is a safety net, not an access control.

## CLI

```bash
python "$SKILL_DIR/scripts/query_cli.py" --show-context
python "$SKILL_DIR/scripts/query_cli.py" --list-sources --search orders
python "$SKILL_DIR/scripts/query_cli.py" "SUMMARIZE orders"
python "$SKILL_DIR/scripts/query_cli.py" --file query_01_orders.sql --param cutoff=2026-09-01 --format csv
```

Dependencies are in [`../requirements.txt`](../requirements.txt).
