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
├── analysis.py             # plots and presentation transforms
├── data/                   # persisted aggregate results
└── figures/                # generated PNG or SVG files
```

Persisted CSV, Parquet, JSON, and JSONL files belong under `data/`, not beside SQL. Computed report
claims use CSV, JSON, or JSONL evidence so the bundled validator can recompute them without executing
caller-controlled code.

## Analytical sequence

For each question:

1. State what the question would establish.
2. Pass the mechanical and domain gates with the scouts' evidence in `SCOUT.md`.
3. Write `query_NN_<purpose>.sql`.
4. Execute the file and inspect the returned output.
5. Persist reused aggregates under `data/`.
6. Compute percentages, rankings, totals, extrema, trend bounds, and superlatives in SQL or Python,
   already in the reader's units and rounding (`%`, millones de GS).
7. Plot the result whenever it has a shape to see (see [Figures](#figures)).
8. Write the answer and the lectura (see [Report contract](#report-contract)).
9. Register each number the lectura cites in `evidence.json` and mark it once, inside its sentence,
   as `<!-- claim: <id> -->`.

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
rendered SQL plus parameters and cutoff. Results are persisted under `data/` in `output_dir`; any
other destination needs a caller-approved mechanism, recorded only after it succeeded.

## Evidence ledger

`evidence.json` lets the validator recompute every number the report cites from `data/`, so the
prose stays readable and the numbers stay true. It has one source of machine-readable completion
state:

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
      "id": "personas-ambos",
      "source": "data/solape_fuentes.csv",
      "operation": "sum",
      "column": "n_ambos",
      "filters": {"comparacion": "personas_cah_vs_fact_salario"},
      "expected": 26877,
      "tolerance": 0,
      "statement": "{value} también aparecen en la fact"
    }
  ]
}
```

Cite each material claim exactly once in `SCOUT.md` as `[claim:<id>]`. Every material claim requires
a non-empty `source`. Claims with `provenance=Observed` also require explicit `scope` and `cutoff`.
Material claims pass only with `resolution=Established` and
`provenance=Confirmed|Observed`.

Supported report operations are `row_count`, `sum`, `min`, `max`, `mean`, `top`, and `group_top`.
All accept `source`, `expected`, `statement`, and optional equality `filters`. Numeric operations use
`column`; `top` uses `label_column` and `value_column`; `group_top` also uses `group_by` and compares
a group-to-label object. `tolerance` defaults to zero.

`statement` is the short tail of the lectura sentence that carries the number, ending where the
marker sits, and contains `{value}`. Write the sentence first, for the reader; then copy its tail
into `statement`. In the [Report contract](#report-contract) example, the sentence ending in
`26.877 también aparecen en la fact` carries the claim above. The validator recomputes the value and
checks that the visible text before the marker ends with the rendered statement, ignoring thousands
separators (`26.877`, `26,877`) and reading a decimal comma (`12,5 %`) as a decimal point. A
paragraph can carry several markers.

The ledger covers every number, percentage, ranking, comparison, extremum, trend, dominant category,
and superlative the lectura states; mark a number at its first mention, and repeat it later without a
marker. Table cells copy the linked `data/` file. If a needed calculation
is unsupported, persist a small derived result under `data/` that reduces it to a supported
operation; the validator never runs code.

## Report contract

`REPORT.md` is a literate analysis written for a human reader who never ran the queries: it shows the
result and explains what is visible in it. Write it in the caller's language. Open with the scope
(sources, window, cutoff, filters) in a short paragraph, then organize it by question, each one in
three parts, **answer -> evidence -> lectura**:

- **Answer**: the first paragraph under the question answers it in one or two plain sentences, then
  names the source and window, and links the question's query file. A reader who stops here has the
  conclusion.
- **Evidence** (`### Resultado`): the embedded figure whenever the result has a shape to see; a small
  table beside it when the reader needs exact values, or alone when the answer is one or two numbers
  with nothing to compare. Link the `data/` file for full detail.
- **Lectura** (`### Lectura`): a short paragraph that walks the reader through the evidence: which
  bar, point, or row to look at, what it shows, what stands out or surprises, and how that answers
  the question. Name the pattern and cite the two or three values that carry it, each with its claim
  marker inside the sentence; the figure and the table carry every other group, row, and bar. Close
  with what the result leaves open or the next question.

An explanation the data did not measure goes in its own paragraph, opened with `Hipótesis:`, and
names the evidence that would settle it.

````markdown
# Fuentes de salario, septiembre 2026

## Pregunta 2: ¿Los créditos de salario de CAH están dentro de la fact?

Casi todos, y la fact además cubre más personas que CAH. Comparamos las personas con crédito de
salario en caja de ahorro (padre 304, GS, sin reversa) contra las que la fact marca como
PAGO SALARIOS, en septiembre 2026.

**Query:** [`query_04_solape_fuentes.sql`](query_04_solape_fuentes.sql)

### Resultado

![Personas con salario en septiembre 2026 según la fuente que las registra](figures/solape_fuentes.png)

Detalle en [`data/solape_fuentes.csv`](data/solape_fuentes.csv).

### Lectura

La barra más alta es la que responde: de las personas con salario en CAH, 26.877 también aparecen
en la fact <!-- claim: personas-ambos -->. Lo que CAH tiene y la fact no es chico, 617 personas <!-- claim: personas-solo-cah -->.
La tercera barra muestra lo contrario: la fact suma 4.253 personas que CAH no registra <!-- claim: personas-solo-fact -->,
así que la fact es la fuente más amplia.

Hipótesis: las 617 personas solo en CAH cobran por un canal que la fact no clasifica como salario.
Lo resolvería cruzar esas cuentas con el tipo de pago de origen.
````

Each question has a `### Lectura` (or `### Reading`) section with at least one claim marker. Embed
short or central SQL fragments when they explain a decision. Put links, image embeds, and claim
markers in report prose, not code blocks. Keep meaningful null results and refuted hypotheses;
leave out operational noise, scout probes, and syntax failures.

## Figures

The figure is the preferred evidence. A plot lets the reader size up magnitudes, shapes, and gaps at
a glance; a table makes them read digits and compare in their head. Whenever the result has a shape
to see (a trend, a jump, a distribution, a ranking, a share of a whole, a gap between groups, even
between two or three of them), plot it, however few rows it has. A long table is a result that
wanted a figure: plot it and leave the full detail in `data/`.

Draw each figure in `analysis.py` with matplotlib (`Agg` backend) from the persisted `data/` file:

- a PNG per question under `figures/`, saved with `dpi=150, bbox_inches="tight"`;
- the answer readable off the figure alone: the categories the answer names (services, months,
  groups) appear as tick labels or annotations. A ranking within groups is one horizontal-bar panel
  per group, labeled with the category names, or a group × category heatmap;
- axes named in the reader's words with units (`Personas`, `Monto (millones de GS)`) and readable
  tick labels (months as `2026-09`, plain numbers with thousands separators instead of a `1e6`
  offset);
- the values that carry the answer annotated on the figure (the lectura cites those), and every
  break it points at (an open month, a level shift) marked;
- embedded under `### Resultado` with a relative inline image link,
  `![<what the figure shows>](figures/<name>.png)`.

Open the PNG and check it against the question and the persisted data before writing the lectura:
someone who sees only the figure can tell the answer, and axes, labels, units, and plotted values
match `data/`. The validator checks PNG or SVG structure and embedding, and warns about each
question that has no figure.

## Final validation

```bash
python "$SKILL_DIR/scripts/validate_investigation.py" "$output_dir"
```

The validator executes no file from `output_dir`. It checks required artifacts, one-time query
indexing, query links, local links, figure structure and embedding, result placement and registration,
material claim state, claim citations, and computed claim values.

The investigation is complete only when the command exits successfully and the ledger includes every
material claim used by the report.
