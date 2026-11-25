# Infrastructure: context, CLI, metadata, and cache

Load this reference when configuring Athena, executing SQL, discovering metadata, or diagnosing the
optional cache.

## Skill location

Use the canonical install under the agent skills directory, normally
`~/.agents/skills/athena-lake-explorer`. Kiro session snapshots under `~/.kiro/sessions/` are frozen
copies and may be stale.

## Fail-closed runtime context

`mlops_utils_package` reads these settings from the environment:

| Variable | Requirement |
|---|---|
| `ENV` | `development` or `production` |
| `PROJECT_NAME` | Existing value or local default `consultas_athena` |
| `ATHENA_CATALOG` | Existing value or local default `AwsDataCatalog` |

The Athena workgroup is not part of this skill's configuration. `mlops_utils_package` resolves it
internally from the execution context:

- **Interactive Space**: role (via STS) → sub-squad → workgroup, looked up in SSM. If that lookup
  fails, it falls back to `ATHENA_WORKGROUP` when the caller's environment already sets it.
- **Batch**: exclusively the workgroup the framework injects into `ATHENA_WORKGROUP`; no SSM lookup,
  no other fallback.

This skill does not read, validate, or override `ATHENA_WORKGROUP`, and it exposes no
`--workgroup` flag. If no workgroup is resolvable, `mlops_utils_package` raises
`AthenaWorkgroupResolutionError` before any query runs; treat that error as authoritative and act on
its message instead of asking the caller to configure a workgroup for this skill.

Inspect local configuration (`ENV`, `PROJECT_NAME`, `ATHENA_CATALOG`) without loading the Athena
backend:

```bash
python "$SKILL_DIR/scripts/query_cli.py" --show-context
```

`ready=true` means `ENV` is valid. It says nothing about workgroup resolution, which only happens
when a query actually runs.

## Python client

```python
from athena_query import query, query_from_file, runtime_context

print(runtime_context())
df = query("DESCRIBE analytics.orders")
df = query_from_file("query_01_orders.sql", cutoff="2026-09-01")
```

`validate_read_only` is a local safety allowlist. It does not parse Athena syntax or prove source,
join, partition, or semantic correctness. Athena execution is the executable check.

## CLI

```bash
python "$SKILL_DIR/scripts/query_cli.py" "SHOW SCHEMAS" --max-rows 50
python "$SKILL_DIR/scripts/query_cli.py" "DESCRIBE analytics.orders" --format json
python "$SKILL_DIR/scripts/query_cli.py" --file query.sql --param cutoff=2026-09-01
```

The CLI accepts `--param` for Jinja variables. It prints at most 200 rows by
default. Text output may truncate with a stderr warning. JSON and CSV return exit code 2 instead of
silently truncating unless the caller passes `--allow-truncated`. `--max-rows` bounds terminal and
model context output, not Athena bytes scanned. Bound scans
with partition filters, aggregation, selected columns, and `LIMIT` for row-level exploration.

## Live metadata

Use the narrowest operation that answers the question:

| Need | Operation |
|---|---|
| Accessible schemas | `SHOW SCHEMAS` |
| Known object | `DESCRIBE schema.object` |
| Tables in one schema | `SHOW TABLES IN schema` |
| Column search | scoped `information_schema.columns` |
| Partition behavior | metadata plus bounded distinct or max checks |

This role cannot run `SHOW CREATE TABLE`. Use `DESCRIBE` and scoped `information_schema.columns`.
Query one schema or a small batch so a broken object does not hide healthy metadata.

Metadata proves structure, not ownership or business meaning. Apply the domain gate before joining a
candidate source.

## Optional metadata cache

The cache suggests candidates. Live metadata remains authoritative. Its default location is:

```text
${XDG_CACHE_HOME:-~/.cache}/athena-lake-explorer/<scope>/schema-cache.json
```

`ATHENA_CACHE_SCOPE` supplies an optional namespace prefix. The effective scope always combines that
prefix with `PROJECT_NAME`, `ENV`, `ATHENA_CATALOG`, and the workgroup `mlops_utils_package` resolves
for the current process (not `ATHENA_WORKGROUP` read directly). Cache operations fail when `ENV` is
absent or when the workgroup cannot be resolved, and the default path is resolved at operation time.

```bash
python "$SKILL_DIR/scripts/fetch_schema.py" --schemas analytics raw
python "$SKILL_DIR/scripts/fetch_schema.py" --check --schemas analytics raw
python "$SKILL_DIR/scripts/fetch_schema.py" --all-schemas
python "$SKILL_DIR/scripts/fetch_schema.py" --search customer_id
```

A search match is never join or semantic evidence. Validate the selected object live and record any
partial or stale schema. A negative search over partial coverage cannot prove absence.

## Diagnosis

- Missing or unresolvable workgroup: `mlops_utils_package` raises `AthenaWorkgroupResolutionError`
  before any query runs; read its message (it names the rejection reason and, when relevant, the
  role or sub-squad) and act on it. This skill does not configure or fall back on workgroups.
- Invalid `ENV`: inspect `--show-context`, then ask the caller for an explicit value.
- Missing `mlops_utils_package`: use an environment with the configured backend.
- Many skill paths under session snapshots: use the canonical install.
- Metadata failure: narrow to one schema and fall back to `SHOW TABLES` plus `DESCRIBE`.
- Cache mismatch: create or refresh the cache under the effective context.
- Cross-domain candidate: stop at the domain gate and obtain source-owned lineage documentation or
  caller confirmation.
