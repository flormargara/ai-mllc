---
name: mllc-operations
description: How the MLLC surface talks to the deterministic core. Use whenever a stage token or the router needs to read state or request a mutation — running initialize, inspect, record-result, or decide, reading the envelope a call returns, or handling a recoverable rejection. Load this before driving any MLLC stage.
---

# MLLC operations protocol

The canonical `.mllc/` state has a single authority: the deterministic core. Every stage token and the router reach it through one thin command, `mllc-kiro`, which returns a uniform JSON envelope you act on. You never edit anything under `.mllc/` directly, and you never reconstruct the core's decisions in prose.

## The one command

Request every read and every mutation through `mllc-kiro`:

- `mllc-kiro inspect` — the compact view: current path, recommended next stage, the optional next stage when one is available (today the optional `deploy` stage, once a model is selected), each stage's results with their derived `selection` and `validity`, and `last_seq`.
- `mllc-kiro compose-context --stage <stage> [--catalog-path <path>] [--binding-config-path <path>] [--artifact-root <path>]` — the engineered context for a stage: the authority order and its references, the result envelope, the effective golden rules for the stage, the resolved binding, the artifact location the stage's skill writes under, and a narrow projection of the current state (relevant current results, the upstream dependency, blockers, decisions still owed, and changes needing review). This is what the framework hands a stage's bound skill; prior history is recovered on demand through `inspect`. The project's golden-rule catalog, in `.kiro/`, is found by itself, so the stage's effective rules ride in the context, each with its statement; pass `--catalog-path` only to point at a different catalog file. The binding configuration defaults to the project's `.kiro/mllc-bindings.json`; pass `--binding-config-path` only to point elsewhere. The artifact location defaults to the harness-native root; pass `--artifact-root` only to send artifacts elsewhere. The skill takes its output location from the context's `artifact_location` (its `stage_dir`) rather than inventing one, and passes it down to any support skill it calls.
- `mllc-kiro initialize` — create or retrieve the initiative (idempotent).
- `mllc-kiro record-result --stage <stage> --content '<json>' --artifact-refs '<json>' [--depends-on '[...]'] --expected-last-seq <n>` — append a result, with its outputs as references (see below). The `content` is the stage's typed request: the common result envelope (see the stage metacontract) alongside the stage's opaque payload. The core validates the envelope and registers the result; a stage never sets selection or validity here.
- `mllc-kiro decide --result-id <id> --decision <kind> --decided-by data_scientist --expected-last-seq <n>` — record a decision.
- `mllc-kiro evaluate-golden-rule --result-id <id> --rule-id <id> --rule-version <n> --mechanism <kind> --outcome <kind> [--applicability '<json>'] [--evidence '<json>'] [--catalog-path <path>] --expected-last-seq <n>` — record a golden-rule evaluation against a result and apply its effect. The verifier reports the `mechanism` it used (`check_determinista`, `atestacion`, or `discusion`) and its `outcome` (`cumple`, `no_cumple`, `no_aplica`, or `evidencia_insuficiente`) with proportional `evidence`; the core resolves the effective force from the catalog. A verifier never names a force.

Add `--root <path>` when the project's state root is not `./.mllc`.

Read `last_seq` from a fresh `inspect` immediately before any mutation, and pass it as `--expected-last-seq`. That is how the core protects a single writer.

## Asking for more context

The engineered context is narrow on purpose. Besides the binding and the artifact location, it carries:

- `artifact_refs` — the artifact references of every result on the current path, one group per stage (`stage`, `result_id`, `refs`), each reference with its `location`, `description`, `skill`, optional `role`, and `auto` (`true` when the core registered it with no description). A stage reads what any earlier stage produced through them, not only its immediate predecessor's outputs.
- `orientation` — where the initiative stands: every stage in order with its `status` (`cerrada`, `en_curso`, `sin_iniciar`), its `current_result_id` and the `result_ids` still on the table; the `current_stage` the initiative is at; where the state and the stage's `artifacts` live; and `more_context`, the requests below.

When the task needs more than that — a prior result's full content, its opaque payload, or a result that is not current — ask MLLC for exactly that result:

- `mllc-kiro inspect --stage <stage>` — that stage's current (`vigente`) result, complete: content, opaque payload, and artifact references.
- `mllc-kiro inspect --result-id <id>` — that result, complete, whatever its selection. Take the id from `orientation` or from `inspect`.

A stage with no current result, or an id that was never recorded, comes back `recoverable` with `kind` `not_found`; for a stage, `details.result_ids` lists its results still on the table, so you can ask for one by id. MLLC is the only source for earlier stages' work: ask for the one result the task needs, and leave the filesystem and the state root to MLLC.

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

The core finds the project's catalog in `.kiro/`, or in the file `--catalog-path` names; with no catalog, no rule resolves, so evaluate a rule only where the project defines one.

## Read the envelope, act on `status`

Each call prints one JSON object. Branch on `status`, not on the exit code:

- `ok` — the call succeeded. Use its `data`. For a mutation, that means the core recorded it.
- `recoverable` — the core refused the request and the state is unchanged. Show the Data Scientist the `message` and the `suggested_actions`, then take one of those actions. A `recoverable` result is not success and does not advance the stage: never report the step as done on the strength of it.
- `error` — an unexpected failure. Show the `message` and stop; do not retry with guessed values.

The envelope already carries the next steps for a rejection, so follow `suggested_actions` rather than inventing recovery logic. A common `recoverable` case is a stale `--expected-last-seq`: re-run `inspect` and retry with the current one.

## What closes a stage

Only an explicit Data Scientist decision closes a stage. A successful `mllc-kiro` call, a passing check, or good-looking metrics are evidence, never a close. Present the recorded result, ask the Data Scientist to decide, and only then record their decision with `decide`. The first five stages close on `aceptar` or `aceptar-condicionalmente`; the terminal `model` stage closes on `seleccionar`. `devolver` and `descartar` do not close a stage.

The optional `deploy` stage closes in **two parts**. First the Data Scientist accepts the authored plan and artifacts with `aceptar` (or `aceptar-condicionalmente`), which makes the result `aceptado` — accepted, but not yet current. Then, once the external deployment (running the productive DAGs, testing, cutover, approvals — all outside the agent's power) has happened and been confirmed, the Data Scientist records their attestation with `atestar`, which makes the result `vigente`. `atestar` is only valid on a deployment result and only after its plan was accepted; it never opens or closes any other stage, and the agent never attests on the Data Scientist's behalf. A redeploy is a new deployment result closed the same two-part way, not an edit.

You never set `selection`, `validity`, or a closure yourself. The core derives selection and validity from the journal on every `inspect`; a decision is the only way to change them, and it flows through `decide`.

## Fallback

If `mllc-kiro` is not installed, call the core directly with the same subcommands and arguments (`mllc-core inspect`, `mllc-core record-result …`); for `compose-context` and `record-result`, add `--config-dir .kiro --artifact-root mllc-artifacts` so the core resolves this project's binding and artifact location. The core prints its raw result on success and a `{"error", "message", "details"}` object on a rejection; treat that object the way you would a `recoverable` envelope. Reaching the core is what matters; the wrapper only shapes the response.
