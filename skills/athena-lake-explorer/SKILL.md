---
name: athena-lake-explorer
description: >
  Explore and analyze AWS Athena data with fail-closed read-only SQL. Use for table or column
  discovery, query validation or reformulation, partitions, domain-safe joins, distributions,
  comparisons, trends, and reproducible investigations. Also use when another agent needs Athena
  evidence or must verify a data source, semantic claim, or report against executed results.
---

# Athena Lake Explorer

Gateway to Athena evidence. Follow one loop: **scope -> scout -> query -> inspect -> verify -> record**.

## 0. Preflight

Complete both checks before any Athena query or delegation.

1. Resolve `SKILL_DIR` to the installed skill, normally
   `~/.agents/skills/athena-lake-explorer`.
2. Print configuration without connecting to Athena:

   ```bash
   python "$SKILL_DIR/scripts/query_cli.py" --show-context
   ```

The preflight is complete only when:

- `ready` is `true`,
- `ENV` is `development` or `production`.

The Athena workgroup is resolved by `mlops_utils_package` from the execution context (interactive
Space role → sub-squad → SSM, or the framework-injected value in batch), not configured by this
skill. If it cannot be resolved, `mlops_utils_package` raises `AthenaWorkgroupResolutionError` before
any query runs; surface that error to the caller instead of asking them to set a workgroup for this
skill. See [`reference/infrastructure.md`](reference/infrastructure.md).

## 1. Fix the scope

Record the question, cutoff, allowed catalogs/schemas, known sources, and constraints. A source
supplied by the caller is evidence, not proof of its mechanics or meaning.

For INVESTIGATION, require an explicit `output_dir` before creating files. Use that directory as
provided. Do not invent a project hierarchy.

Treat the supplied schemas as the **domain boundary**. A candidate outside that boundary requires
caller confirmation or source-owned documentation supplied by the caller that states the
cross-domain relationship. A mapping table is evidence only when source-owned documentation
confirms its ownership and mapping purpose.

Matching names, compatible types, overlapping numeric IDs, plausible labels, and partial join
coverage do not establish a cross-domain relationship.

## 2. Choose the mode

| Mode | Use when | Output |
|---|---|---|
| **QUICK** | Closed single-source question answerable with a few bounded checks | Chat answer, no artifacts |
| **INVESTIGATION** | Open analysis, source discovery, any join, multiple questions, plots, or resumable work | Reproducible artifacts in `output_dir` |

Open-ended work remains INVESTIGATION even when the caller supplies a starter table or query.

## 3. Pass both gates

### Mechanical gate

Before presenting or executing analytical SQL, establish what the request needs:

- exact catalog, schema, and object,
- relevant columns and types,
- observed row uniqueness or cardinality with scope,
- partition meaning and explicit cutoff or range,
- one rendered, read-only statement,
- an exploratory row limit or an aggregation that bounds output.

`validate_read_only` proves only that a statement is safe to attempt. Athena execution proves that
it is executable. Neither proves business meaning.

### Domain gate for every join

Any query that joins sources uses INVESTIGATION. A join is ready only when `SCOUT.md` records:

- source ownership or lineage for both sides,
- key types and normalization,
- uniqueness or fan-out on the joined keys,
- match and unmatched rates at a stated scope,
- a positive anchor from the question when one exists,
- contradictions checked against prior evidence.

If ownership or meaning is unresolved, the join is blocked. Re-scout or ask the caller. Do not use a
material hypothesis to choose a source, join, universe, filter, status, unit, or currency.

## 4. Delegate scouting until material gaps close

Delegate source discovery, source comparison, concept investigation, uncertain grain or semantics,
new joins, non-obvious partitions, and multi-query planning.

A scout returns one status:

- `Resolved`: every material check has evidence;
- `Follow-up required`: the next bounded scouting question is named;
- `Blocked`: caller input or unavailable evidence is required.

When status is `Follow-up required`, delegate the named follow-up. The orchestrator may run a bounded
verification against a nominated source, but does not take over broad discovery. When status is
`Blocked`, ask the caller or stop that branch.

The orchestrator reviews scout evidence and owns `SCOUT.md`. Scouts do not write investigation
artifacts. Request and result contracts live in [`reference/scouting.md`](reference/scouting.md).

## 5. Record claims without promotion

Keep mechanics and meaning separate:

- **Mechanical observation**: rows, types, uniqueness, partitions, or measured coverage.
- **Semantic claim**: what a row, code, status, unit, relationship, null, or field means.

Record every semantic claim with two fields:

- `provenance=Confirmed | Observed | None`
- `resolution=Established | Hypothesis | Unknown`

`Confirmed` means the caller, metadata comment, or supplied document stated the meaning. `Observed`
means a bounded measurement supports a pattern but does not define it. A measured pattern may still
be `resolution=Hypothesis`.

Claims are source-scoped. A claim from a sibling table does not transfer to the selected source.
Column names and values such as `CONFIRMED`, `created_date`, or `amount` do not define completion,
event time, or currency by themselves.

A material `Hypothesis` or `Unknown` blocks the affected branch. Non-material hypotheses may proceed
only when labeled in `SCOUT.md` and `REPORT.md`.

## 6. Execute and inspect

### QUICK

1. Pass the gates directly.
2. Run bounded SQL with `scripts/query_cli.py`.
3. Inspect the returned value.
4. Answer with source, cutoff, evidence, and material limitation.

A failed query, ambiguous source, or blocked material claim means QUICK is incomplete.

### INVESTIGATION

1. Read existing `SCOUT.md`, `QUERIES.md`, and `REPORT.md` when resuming.
2. Complete scouting and merge evidence into `SCOUT.md`.
3. Save each analytical query as `query_NN_<purpose>.sql`.
4. Execute from the SQL file and persist reused aggregates under `data/`.
5. Generate plots under `figures/` and embed each one in `REPORT.md`.
6. Register material semantic claims and computed report claims in `evidence.json`. Each computed
   claim names a persisted CSV, JSON, or JSONL source, a declarative operation, and a visible
   `{value}` statement template that the validator reconciles with `REPORT.md`.
7. Cite every material scout claim as `[claim:<id>]` and every computed report claim as
   `<!-- claim: <id> -->`.
8. Run the investigation validator:

   ```bash
   python "$SKILL_DIR/scripts/validate_investigation.py" "$output_dir"
   ```

Full artifact and report rules live in [`reference/investigation.md`](reference/investigation.md).

## 7. Interpret at the measured level

State what the result supports. Label an unmeasured business explanation as `Hypothesis` and name the
missing evidence. A correlation by age, geography, or time does not establish customer motivation,
tariffs, consumption, urbanization, adoption, or causality.

Compute percentages, rankings, extrema, totals, and superlatives in SQL or a declarative
`evidence.json` assertion. Do not copy them from visual inspection or mental arithmetic.

## Operational guardrails

- Use one read-only statement: `SELECT`, `WITH ... SELECT`, `SHOW`, `DESCRIBE`, or `EXPLAIN`.
- Use `DESCRIBE` and scoped `information_schema`; this role cannot run `SHOW CREATE TABLE`.
- Use `assets/athena_query.py` or `scripts/query_cli.py` and preserve Jinja `StrictUndefined`.
- Filter partitions before aggregation. Distinguish snapshots from events.
- Keep samples and printed results bounded. The CLI prints at most 200 rows by default; JSON/CSV
  truncation requires explicit `--allow-truncated`.
- The bundled CLI does not persist to S3. Use only a caller-approved available mechanism, or report
  a blocker instead of inventing a command or claiming persistence.

## Completion

QUICK is complete when the configuration and both gates passed, Athena output was inspected, and the
answer names its source, range, evidence, and uncertainty.

INVESTIGATION is complete when:

- no material claim or join remains `Hypothesis` or `Unknown`,
- every analytical SQL is executable and indexed once,
- persisted results are under `data/` and recorded in `QUERIES.md`,
- every material claim and computed report claim is declared in `evidence.json`, cited once, and
  passes declarative validation,
- every generated figure is valid and embedded,
- `validate_investigation.py` exits successfully.
