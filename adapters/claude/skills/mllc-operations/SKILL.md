---
name: mllc-operations
description: 'The MLLC operations protocol — how the Claude Code surface talks to the deterministic core through the mllc-core CLI (initialize, inspect, compose-context, record-result, decide, evaluate-golden-rule), reads its result, and handles a recoverable rejection. Load before driving any MLLC stage token or the /mllc router, whenever you need to read .mllc/ state or request a mutation.'
---

# MLLC operations protocol

The canonical `.mllc/` state has a single authority: the deterministic core. Every stage token and the router reach it through one thin command, `mllc-core`, which prints a JSON result you act on. You never edit anything under `.mllc/` directly, and you never reconstruct the core's decisions in prose.

`mllc-core` is the harness-agnostic core CLI, shared by every MLLC adapter. The Claude Code adapter renders the delivery surface — the Agent Skills and the rules — and reaches state through this one CLI; it ships no behavioral wrapper of its own, so there is one path to canonical state and no second place for logic to drift.

## The one command

Request every read and every mutation through `mllc-core`:

- `mllc-core inspect` — the compact view: current path, recommended next stage, the optional next stage when one is available (the optional `deploy` stage, once a model is selected), each stage's results with their derived `selection` and `validity`, and `last_seq`.
- `mllc-core compose-context --stage <stage> --config-dir .claude --artifact-root mllc-artifacts [--catalog-path <path>]` — the engineered context for a stage: the authority order and references, the result envelope, the effective golden rules for the stage, the stage's `binding`, its `artifact_location`, and a narrow projection of the current state (relevant current results, the upstream dependency, blockers, decisions still owed, and changes needing review). This is what the framework hands a stage's bound skill. Always pass `--config-dir .claude` and `--artifact-root mllc-artifacts`: they are this Claude Code surface's paths, and the core resolves the binding and the artifact location from them.
  - **the binding** — the `binding` field names the `nuclear` skill that carries the stage's scientific work and its `support` skills. Load the nuclear skill it names. The Data Scientist may override a stage's binding in the project's binding configuration; substituting a binding never changes the contract or the expected result.
  - **the artifact location** — the bound skill writes its outputs under the context's `artifact_location.stage_dir`, a path outside the `.mllc/` state root. A nuclear skill passes that directory to any support skill it invokes; a support skill writes where it is handed.

  The core finds the project's golden-rule catalog in the config directory by itself, so the stage's effective rules ride in the context, each with its statement. Pass `--catalog-path` only to point at a different catalog file.
- `mllc-core initialize` — create or retrieve the initiative (idempotent).
- `mllc-core record-result --stage <stage> --config-dir .claude --artifact-root mllc-artifacts --content '<json>' --artifact-refs '<json>' [--depends-on '[...]'] --expected-last-seq <n>` — append a result, with its outputs as references (see below). Pass the same paths as for `compose-context`. The `content` is the stage's typed request: the common result envelope (see the `mllc-metacontract`) alongside the stage's opaque payload. The core validates the envelope and registers the result; a stage never sets selection or validity here.
- `mllc-core decide --result-id <id> --decision <kind> --decided-by data_scientist --expected-last-seq <n>` — record a decision.
- `mllc-core evaluate-golden-rule --config-dir .claude --result-id <id> --rule-id <id> --rule-version <n> --mechanism <kind> --outcome <kind> [--applicability '<json>'] [--evidence '<json>'] [--catalog-path <path>] --expected-last-seq <n>` — record a golden-rule evaluation against a result and apply its effect. The verifier reports the `mechanism` it used (`check_determinista`, `atestacion`, or `discusion`) and its `outcome` (`cumple`, `no_cumple`, `no_aplica`, or `evidencia_insuficiente`) with proportional `evidence`; the core resolves the effective force from the catalog. A verifier never names a force.

Add `--root <path>` when the project's state root is not `./.mllc`.

Read `last_seq` from a fresh `inspect` immediately before any mutation, and pass it as `--expected-last-seq`. That is how the core protects a single writer.

## Asking for more context

The engineered context is narrow on purpose. Besides the binding and the artifact location, it carries:

- `artifact_refs` — the artifact references of every result on the current path, one group per stage (`stage`, `result_id`, `refs`), each reference with its `location`, `description`, `skill`, optional `role`, and `auto` (`true` when the core registered it with no description). A stage reads what any earlier stage produced through them, not only its immediate predecessor's outputs.
- `orientation` — where the initiative stands: every stage in order with its `status` (`cerrada`, `en_curso`, `sin_iniciar`), its `current_result_id` and the `result_ids` still on the table; the `current_stage` the initiative is at; where the state and the stage's `artifacts` live; and `more_context`, the requests below.

When the task needs more than that — a prior result's full content, its opaque payload, or a result that is not current — ask MLLC for exactly that result:

- `mllc-core inspect --stage <stage>` — that stage's current (`vigente`) result, complete: content, opaque payload, and artifact references.
- `mllc-core inspect --result-id <id>` — that result, complete, whatever its selection. Take the id from `orientation` or from `inspect`.

A stage with no current result, or an id that was never recorded, is a `not_found` rejection; for a stage, `details.result_ids` lists its results still on the table, so you can ask for one by id. MLLC is the only source for earlier stages' work: ask for the one result the task needs, and leave the filesystem and the state root to MLLC.

## Register every output as a reference

Every output a stage produces — report, plot, SQL, script, export — is registered as a reference of the result you record, so the Data Scientist and the next stage know where each piece of information is and where it came from. Pass one object per output in `--artifact-refs`:

```json
[{"location": "<stage_dir>/catalogo_features.md", "description": "Catálogo de features priorizadas, con cobertura y riesgo de leakage", "skill": "<skill that wrote it>", "role": "catálogo"}]
```

- `"location"` — where the output lives: a path under the context's `artifact_location.stage_dir`, or another location such as an object-store URI.
- `"description"` — what the output is, in one sentence the Data Scientist understands without opening it.
- `"skill"` — the skill that produced it: the nuclear skill, or the support skill that wrote it.
- `"role"` — optional, free text.

A reference missing `location`, `description` or `skill` is a `validation_error` and nothing is recorded: complete it and retry. On every record the core also registers each file under the stage directory that no reference names, with no description and attributed to the nuclear skill, so an undescribed output still shows up — as undescribed. Describe each output yourself. Keep working files under `scratch/` inside the stage directory; the core never registers them.

## Golden rules: the verifier reports, the core resolves the force

A golden rule is an evolving Data Science practice that guides a stage with an explicit force. You run its check — a deterministic script, an attestation you record, or a discussion you summarize — and hand the core the result. You never decide how strong the rule is: the effective force (`bloqueante`, `alerta`, or `sugerencia`) comes from the project catalog by rule id and version, and the core applies it. `evaluate-golden-rule` has no force argument, and a result you submit may not carry one.

Only an active rule whose effective force is `bloqueante` and whose outcome is `no_cumple` or `evidencia_insuficiente` blocks: the affected result is marked as requiring review, exactly like an upstream substitution, and its stage cannot close until the Data Scientist resolves it (record a fresh revision, or `decide … --decision revalidar`). Missing evidence never becomes a silent pass. A draft rule never blocks, whatever its outcome. Every other case — a satisfied check, a non-applicable rule, or a rule whose force is `alerta` or `sugerencia` — is recorded and surfaced, and leaves the stage free to close.

The core finds the project's catalog in the config directory (`--config-dir .claude`), or in the file `--catalog-path` names; with no catalog, no rule resolves, so evaluate a rule only where the project defines one.

## Read the result, act on it

Each call prints one JSON object and sets its exit code:

- **Success** (exit 0) — the object is the operation's result. Use it. For a mutation, that means the core recorded it.
- **Rejection** (exit 1) — the object is a structured error, `{"error", "message", "details"}`, and the state is unchanged. The `error` field names the cause (`conflict`, `validation_error`, `not_found`, `incompatible_schema`). A rejection is a normal turn in the conversation, not a crash: show the Data Scientist the `message`, take the matching corrective step, and never report the step as done on the strength of a rejection.

Common corrective steps, by `error`:

- `conflict` — re-run `inspect` to read the current `last_seq` and path, then retry with the matching `--expected-last-seq`. If a stage is out of order, close its predecessor first, or reference a result that has actually been recorded.
- `validation_error` — correct the argument the `message` names, then retry.
- `not_found` — no initiative exists in this `.mllc/` root yet; run `initialize` (or `/mllc-intake`) first. From `inspect --stage` or `--result-id`, it means that stage or result has nothing to return (see *Asking for more context*).
- `incompatible_schema` — the journal was written by a newer core; run `migrate` before mutating state.

A stale `--expected-last-seq` is the common `conflict`: re-run `inspect` and retry with the current one.

## What closes a stage

Only an explicit Data Scientist decision closes a stage. A successful `mllc-core` call, a passing check, or good-looking metrics are evidence, never a close. Present the recorded result, ask the Data Scientist to decide, and only then record their decision with `decide`. The first five stages close on `aceptar` or `aceptar-condicionalmente`; the terminal `model` stage closes on `seleccionar`. `devolver` and `descartar` do not close a stage.

The optional `deploy` stage closes in **two parts**. First the Data Scientist accepts the authored plan and artifacts with `aceptar` (or `aceptar-condicionalmente`), which makes the result `aceptado` — accepted, but not yet current. Then, once the external deployment (running the productive DAGs, testing, cutover, approvals — all outside the agent's power) has happened and been confirmed, the Data Scientist records their attestation with `atestar`, which makes the result `vigente`. `atestar` is only valid on a deployment result and only after its plan was accepted; it never opens or closes any other stage, and the agent never attests on the Data Scientist's behalf. A redeploy is a new deployment result closed the same two-part way, not an edit.

You never set `selection`, `validity`, or a closure yourself. The core derives selection and validity from the journal on every `inspect`; a decision is the only way to change them, and it flows through `decide`.
