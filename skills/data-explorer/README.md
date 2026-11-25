# Data Explorer

A model-invoked and user-invoked skill for fail-closed exploration of tabular data. It runs on local
files with DuckDB by default, or on any database the project declares through SQLAlchemy. It validates
the configuration before connecting, keeps source discovery inside an explicit domain boundary,
executes read-only SQL, and verifies durable reports against persisted results.

It derives from an Athena-specific explorer; the method (scouting, gates, claims, validated reports)
is unchanged and the data access is now neutral.

## Modes

- **QUICK** answers a closed question after configuration, mechanical, and domain checks.
- **INVESTIGATION** fans out scout subagents in parallel, then produces SQL, scout memory, aggregate
  results, a figure per question, report assertions, and a narrative Markdown report under a
  caller-provided directory.

## How it works

```mermaid
flowchart TD
    A[Question] --> B[Check data configuration]
    B --> C{Choose mode}

    C -->|QUICK| Q1[Validate the known source]
    Q1 --> Q2[Run bounded read-only SQL]
    Q2 --> Q3[Inspect the result]
    Q3 --> Z[Answer with evidence]

    C -->|INVESTIGATION| I1[Identify bounded evidence questions]
    I1 --> I2

    subgraph EX["Independent scouts that can run in parallel"]
        I2[Delegate one scout per independent question]
        I2 --> S1["<i>...</i>"]
        I2 --> S2["<i>Example scout: find the service catalog</i>"]
        I2 --> S3["<i>Example scout: find an age source</i>"]
    end


    S1 --> I3[Consolidate scout evidence]
    S2 --> I3
    S3 --> I3
    I3 --> I4{Material gaps remain?}
    I4 -->|Yes| I5[Delegate a bounded follow-up scout]
    I5 --> I2
    I4 -->|No| I6[Validate the selected sources]
    I6 --> I7[Run iterative read-only SQL]
    I7 --> I8[Inspect and interpret results]
    I8 --> I9[Save SQL, data, figures, and report]
    I9 --> I10[Validate artifacts and claims]
    I10 --> Z
```

### Flujo simplificado para diapositivas

Esta versión conserva los puntos de control y el loop de scouts, pero omite los detalles de implementación:

```mermaid
flowchart TD
    A[Pregunta] --> B[Revisar el contexto y elegir el modo]
    B -->|QUICK| Q[Validar la fuente conocida]
    B -->|INVESTIGATION| S[Ejecutar scouts independientes en paralelo]
    S --> G{¿Quedan gaps materiales?}
    G -->|Sí| S
    G -->|No| V[Validar fuentes, joins y dominio]
    Q --> V
    V --> R[Ejecutar SQL read-only y acotado]
    R --> E[Verificar resultados y artefactos]
    E --> Z[Respuesta o informe con evidencia]
```

## Runtime

DuckDB in memory over the project's files is the default; `DATA_ENGINE=sqlalchemy` with `DATA_URL`
points the same skill at a database. See [`reference/engines.md`](reference/engines.md). Inspect the
effective configuration without connecting:

```bash
python scripts/query_cli.py --show-context
```

Then discover sources and execute bounded read-only SQL:

```bash
python scripts/query_cli.py --list-sources --search orders
python scripts/query_cli.py "DESCRIBE orders"
python scripts/query_cli.py --file query.sql --param cutoff=2026-09-01
```

The local SQL validator checks only single-statement read-only safety. Live execution establishes
executability; scouting and the domain gate establish source and join validity.

## Investigation artifacts

```text
<output_dir>/
├── SCOUT.md
├── REPORT.md
├── QUERIES.md
├── query_01_<purpose>.sql
├── analysis.py             # plots and presentation transforms
├── evidence.json           # declarative material and computed claims
├── data/                   # persisted aggregate results
└── figures/                # embedded plots
```

Validate an investigation before delivery:

```bash
python scripts/validate_investigation.py <output_dir>
```

The validator checks artifact links, query indexing, result placement, declarative claim values, and
figure embedding and structure. It never executes files from the investigation directory. Runtime
Python dependencies are pinned in [`requirements.txt`](requirements.txt).

## Documentation map

- [`SKILL.md`](SKILL.md): execution steps and completion gates.
- [`reference/scouting.md`](reference/scouting.md): source, domain, join, and scout contracts.
- [`reference/investigation.md`](reference/investigation.md): artifacts and report verification.
- [`reference/engines.md`](reference/engines.md): engines, configuration, and CLI.
