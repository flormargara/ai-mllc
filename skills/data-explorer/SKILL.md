---
name: data-explorer
description: >
  Explore and analyze tabular data with fail-closed read-only SQL, on local files (DuckDB, the
  default) or on the database the project declares. Use for table or column discovery, query
  validation or reformulation, cutoffs, domain-safe joins, distributions, comparisons, trends, and
  reproducible investigations. Also use when another skill needs data evidence or must verify a data
  source, semantic claim, or report against executed results.
---

# Data Explorer

Gateway to data evidence. Follow one loop: **scope -> scout -> query -> inspect -> verify -> record**.

## 0. Preflight

Complete both checks before any query or delegation.

1. Resolve `SKILL_DIR` to the directory of this `SKILL.md`.
2. Read the Tooling section of the project's local constitution: it says where the data lives and
   which engine to use. With nothing declared, the default is DuckDB in memory over the project's
   files.
3. Print the configuration without connecting:

   ```bash
   python "$SKILL_DIR/scripts/query_cli.py" --show-context
   ```

The preflight is complete only when `ready` is `true`. If it is not, report the `errors` to the caller
instead of guessing a configuration. Engines and their settings: see
[`reference/engines.md`](reference/engines.md).

## 1. Fix the scope

Record the question, cutoff, allowed sources (files, schemas or tables), known sources, and constraints. A source
supplied by the caller is evidence, not proof of its mechanics or meaning.

For INVESTIGATION, require an explicit `output_dir` before creating files. Use that directory as
provided. Do not invent a project hierarchy.

Treat the supplied sources as the **domain boundary**. A candidate outside that boundary requires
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

- exact source: file path, or schema and table,
- relevant columns and types,
- observed row uniqueness or cardinality with scope,
- the time column's meaning and an explicit cutoff or range,
- one rendered, read-only statement,
- an exploratory row limit or an aggregation that bounds output.

`validate_read_only` proves only that a statement is safe to attempt. Execution proves that it is
executable. Neither proves business meaning.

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

## 4. Fan out scout subagents, then integrate

Scouting runs in **scout subagents**, each in a clean context. You are the orchestrator: you plan,
dispatch, wait, and integrate.

1. Split the open work into independent scouting questions: one per source to find or compare, per
   concept, per join, per non-obvious partition. A user request with several analysis questions
   usually yields one scout per question.
2. Read [`reference/scouting.md`](reference/scouting.md) and fill its Scout request for each scout.
   Dispatch every independent scout in the **same turn**, as parallel subagent calls, on the
   cheapest subagent that can run the query CLI.
3. Wait for all of them; analytical SQL starts once every scout has returned.
4. Integrate the results yourself into `SCOUT.md`; scouts write no files.
5. Dispatch the next wave from the statuses: `Resolved` (every material check has evidence),
   `Follow-up required` (the named bounded question becomes a new scout, batched with the other
   follow-ups), or `Blocked` (ask the caller or stop that branch).

Scouting is complete when every material gap is `Resolved` or put to the caller.

When the session offers no subagent tool, say so to the user in one line and run the same scouting
questions inline, one at a time, with the same result contract.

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
2. Fan out scout subagents (§4) and integrate their evidence into `SCOUT.md`.
3. Save each analytical query as `query_NN_<purpose>.sql`.
4. Execute from the SQL file and persist reused aggregates under `data/`.
5. Plot every result that has a shape to see (trend, ranking, distribution, share, gap between
   groups) with `analysis.py`, save it under `figures/`, and open the PNG to check it.
6. Write `REPORT.md` for a human reader: per question, the answer, the figure, and a lectura that
   walks the reader through it.
7. Register the numbers the lectura cites in `evidence.json` and mark each one inside its sentence
   as `<!-- claim: <id> -->`; cite material scout claims in `SCOUT.md` as `[claim:<id>]`.
8. Run the investigation validator. Fix every error; answer each figure warning with a figure, or
   keep the table when the answer is one or two numbers with nothing to compare:

   ```bash
   python "$SKILL_DIR/scripts/validate_investigation.py" "$output_dir"
   ```

Artifacts, report contract, figures, and the ledger format live in
[`reference/investigation.md`](reference/investigation.md); read it before writing `REPORT.md`.

## 7. Interpret at the measured level

Explain what the result shows and what it means for the question: what stands out, what surprised
you, what it rules out, and which question it opens next. An explanation the data did not measure
(motivation, causality, a business reason behind a pattern) is welcome as a labeled `Hipótesis` that
names the evidence that would settle it.

Compute percentages, rankings, extrema, totals, and superlatives in SQL or Python from persisted
data, and register the cited ones in `evidence.json`; the validator recomputes them.

## Operational guardrails

- Use one read-only statement: `SELECT`, `WITH ... SELECT`, `FROM`, `SHOW`, `DESCRIBE`, `SUMMARIZE`,
  or `EXPLAIN`. Writing, copying, attaching or installing is refused.
- Discover sources with `query_cli.py --list-sources [--search <text>]`, `DESCRIBE`, or scoped
  `information_schema`.
- Use `assets/data_query.py` or `scripts/query_cli.py` and preserve Jinja `StrictUndefined`.
- Filter by the cutoff before aggregating. Distinguish snapshots from events.
- Keep samples and printed results bounded. The CLI prints at most 200 rows by default; JSON/CSV
  truncation requires explicit `--allow-truncated`.
- Persist results only under `output_dir`. Never modify the source data.

## Completion

QUICK is complete when the configuration and both gates passed, the output was inspected, and the
answer names its source, range, evidence, and uncertainty.

INVESTIGATION is complete when:

- scouting ran in subagents (or the user was told none were available),
- no material claim or join remains `Hypothesis` or `Unknown`,
- every question whose result has a shape to see shows it as an embedded figure, and its lectura
  explains the figure in prose a reader who skips the SQL can follow,
- every analytical SQL is executable and indexed once,
- persisted results are under `data/` and recorded in `QUERIES.md`,
- every material claim and computed report claim is declared in `evidence.json`, cited once, and
  passes declarative validation,
- every generated figure is valid and embedded,
- `validate_investigation.py` exits successfully.
