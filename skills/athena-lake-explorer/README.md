# Athena Lake Explorer

A model-invoked and user-invoked skill for fail-closed AWS Athena exploration. It validates runtime
configuration before connecting, keeps source discovery inside an explicit domain boundary, executes
read-only SQL, and verifies durable reports against persisted results.

## Modes

- **QUICK** answers a closed question after configuration, mechanical, and domain checks.
- **INVESTIGATION** produces SQL, scout memory, aggregate results, optional plots, report assertions,
  and a Markdown report under a caller-provided directory.

## How it works

```mermaid
flowchart TD
    A[Question] --> B[Check Athena context]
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

The client requires `ENV=development|production`. The Athena workgroup is not configured here:
`mlops_utils_package` resolves it from the execution context (interactive Space role → sub-squad →
SSM, or the framework-injected value in batch) and fails closed on its own if no workgroup is usable.
Inspect effective local values without querying Athena:

```bash
python scripts/query_cli.py --show-context
```

Then execute bounded read-only SQL:

```bash
python scripts/query_cli.py "SHOW SCHEMAS" --max-rows 50
python scripts/query_cli.py "DESCRIBE analytics.orders"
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
├── analysis.py             # optional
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

## v2.2.0 workgroup delegation

- delegates Athena workgroup resolution entirely to `mlops_utils_package`
  (`athena_workgroup_resolver`); this skill no longer reads, validates, or overrides
  `ATHENA_WORKGROUP` and no longer exposes a `--workgroup` CLI flag;
- scopes the metadata cache by project, environment, catalog, and the workgroup
  `mlops_utils_package` resolves for the current process.

## v2.1.1 bugfix scope

- adds offline runtime-context inspection;
- blocks unproven cross-domain joins;
- requires follow-up scouting for material gaps;
- blocks material semantic hypotheses;
- bounds CLI output;
- uses declarative `evidence.json` claims instead of executing investigation code;
- verifies reports and figures before completion;
- adds regression evals for plausible wrong joins and unsupported report claims.

## Documentation map

- [`SKILL.md`](SKILL.md): execution steps and completion gates.
- [`reference/scouting.md`](reference/scouting.md): source, domain, join, and scout contracts.
- [`reference/investigation.md`](reference/investigation.md): artifacts and report verification.
- [`reference/infrastructure.md`](reference/infrastructure.md): runtime, CLI, metadata, and cache.
