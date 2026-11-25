# Investigation: SQL, report, and verification

Load this reference for INVESTIGATION mode. The caller supplies `output_dir`; create no hierarchy
outside it.

## Resume before creating

Read `SCOUT.md`, `QUERIES.md`, `REPORT.md`, and `evidence.json` when present. Reuse evidence and
results only when source, rendered SQL, parameters, cutoff, and environment still match. Continue
query numbering.

## Artifact set

```text
<output_dir>/
├── SCOUT.md
├── REPORT.md
├── QUERIES.md
├── evidence.json           # declarative material and computed claims
├── query_01_<purpose>.sql
├── analysis.py             # optional presentation transforms and plots
├── data/                   # persisted aggregate results
└── figures/                # generated PNG or SVG files
```

Persisted CSV, Parquet, JSON, and JSONL files belong under `data/`, not beside SQL. Computed report
claims use CSV, JSON, or JSONL evidence so the bundled validator can recompute them without executing
caller-controlled code.

## Analytical sequence

For each question:

1. State what the question would establish.
2. Pass the mechanical and domain gates. Merge scout evidence into `SCOUT.md`.
3. Write `query_NN_<purpose>.sql`.
4. Execute the file and inspect the returned output.
5. Persist reused aggregates under `data/`.
6. Compute percentages, rankings, totals, extrema, trend bounds, and superlatives in SQL or Python.
7. Add a declarative assertion and a `{value}` statement template for each material computed claim
   to `evidence.json`.
8. Cite its ID once in `REPORT.md` as `<!-- claim: <id> -->`.
9. Write only the interpretation supported by the assertion. Label unmeasured explanations.

A changed universe, join, aggregation, or meaning gets a new numbered SQL file. A presentation-only
fix updates the same file. Probe queries remain ephemeral unless a failed result is evidence.

## Query index

Each analytical SQL appears exactly once in `QUERIES.md`:

```markdown
# Query index

| File | Question | Inputs and cutoff | Result |
|---|---|---|---|
| `query_01_orders_by_day.sql` | Daily completed orders | `start=...`, `end=...` | `data/orders_by_day.csv` |
```

For persisted results record execution date, format, shape, environment, and a fingerprint of
rendered SQL plus parameters and cutoff. The bundled CLI has no S3 writer. Use a caller-approved
available mechanism or report a blocker; record an S3 URI only after successful persistence.

## Evidence ledger

`evidence.json` has one source of machine-readable completion state:

```json
{
  "version": 1,
  "material_claims": [
    {
      "id": "completed-status-meaning",
      "provenance": "Confirmed",
      "resolution": "Established",
      "source": "caller statement"
    }
  ],
  "report_claims": [
    {
      "id": "monthly-maximum",
      "source": "data/monthly.csv",
      "operation": "max",
      "column": "n_transactions",
      "expected": 5471770,
      "tolerance": 0,
      "statement": "Maximum monthly transactions: {value}."
    }
  ]
}
```

Cite each material claim exactly once in `SCOUT.md` as `[claim:<id>]`. Every material claim requires
a non-empty `source`. Claims with `provenance=Observed` also require explicit `scope` and `cutoff`.
Material claims pass only with `resolution=Established` and
`provenance=Confirmed|Observed`.

Supported report operations are `row_count`, `sum`, `min`, `max`, `mean`, `top`, and `group_top`.
All accept `source`, `expected`, `statement`, and optional equality `filters`. `statement` is a
single-line plain-text template and must contain `{value}`. Put its rendered visible text immediately
before the claim marker in the same paragraph. The validator recomputes the value from data and
compares it with that visible AST text. Numeric operations use `column`; `top` uses
`label_column` and `value_column`; `group_top` also uses `group_by` and compares a group-to-label
object. `tolerance` defaults to zero.

The ledger must cover every material number, percentage, ranking, comparison, extremum, trend,
dominant category, and superlative in the report. If a needed calculation is unsupported, persist a
small derived result that reduces it to a supported operation instead of adding executable code to
the investigation directory.

## Report contract

Organize `REPORT.md` by question:

````markdown
# <Investigation>

## Question 1: <what are we testing?>
Validated source, scope, and reason.

**Query:** [`query_01_<purpose>.sql`](query_01_<purpose>.sql)

### Result
A small table and/or embedded plot.

### Reading
Maximum monthly transactions: 5471770. <!-- claim: monthly-maximum -->

An unmeasured explanation, labeled `Hypothesis`, plus the missing evidence.
````

Each question has a `### Reading` or `### Lectura` section and at least one computed claim marker.
Every generated figure uses a relative inline Markdown image link. Put links, image embeds, and claim
markers in report prose, not code blocks. Confirm axes, labels, units, and plotted values against
persisted data. The validator ignores code examples, parses inline image links, and validates PNG
structure or SVG XML; analytical correctness belongs in `evidence.json`.

## Final validation

```bash
python "$SKILL_DIR/scripts/validate_investigation.py" "$output_dir"
```

The validator executes no file from `output_dir`. It checks required artifacts, one-time query
indexing, query links, local links, figure structure and embedding, result placement and registration,
material claim state, claim citations, and computed claim values.

The investigation is complete only when the command exits successfully and the ledger includes every
material claim used by the report.
