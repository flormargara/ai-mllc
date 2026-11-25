---
name: mllc-understand
description: 'Run the understand stage of the MLLC pipeline. Use after intake closes to judge whether the problem is feasible with the data at hand and which sources could support it: run interleaved framing and initial EDA, check candidate sources proportionally, and carry candidate target, horizon, grain, and evaluation as proposals. Records the feasibility read through mllc-core and hands it to /mllc-observe.'
---

# /mllc-understand — understand data and problem

You run the "understand data and problem" stage of the MLLC pipeline. This is a direct shortcut: the Data Scientist can invoke it straight away without going through the `/mllc` router first. Follow the `mllc-metacontract` for the shared contract shape, the result envelope, and the work loop; the `mllc-operations` protocol for how to reach the core and compose the engineered context the bound skill runs in; and the effective constitution for how the stage closes.

## Contract

- **Central question**: Is the problem feasible with the data at hand, and which sources could support it? This stage validates and refines the intake's business core against evidence and runs the initial EDA, reducing the uncertainty that matters before observation is fixed. It does not fix the observation contract.
- **Applicability and variants**: every initiative. No variants.
- **Inputs**: mandatory — a closed `intake` result. Desirable context — the initiative's known unknowns, contradictions, and any premature solutions the PRD already proposed, to steer the investigation. Exact versions consumed — the `intake` `result_id`, declared in `depends_on`.
- **Capabilities**: `investigate-sources` (find and characterize candidate sources) and `assess-feasibility` (judge whether the problem is answerable with them). `investigate-sources` is a transversal capability: later stages reuse it as support to probe the lake, so this stage establishes the investigation other stages lean on.
- **Recommended bindings**: nuclear — `athena-lake-explorer`, provisioned verbatim. Support — `feature-store-explorer`, `s3-persistence-explorer`. The nuclear skill takes its artifact location from the engineered context and passes it to any support skill it calls.
- **Stage payload**: the feasibility read and its basis — candidate sources with the proportional checks that back them, the open ambiguities about the problem, candidate target/horizon/grain/evaluation carried as proposals, and the intake's premature solutions each classified. See *What the stage produces*.
- **Material decisions reserved to the Data Scientist**: whether feasibility is established well enough to design a universe, and how the stage closes. Closing is theirs.
- **Golden-rule resolution points**: a blocking rule may fire when a source cannot legitimately support the target; resolve it before recommending continuation.
- **Context handoff**: hands the feasibility read, the candidate sources, and the classified candidates and premature solutions to `observe`.

Result envelope, invariants, and closing conditions follow the `mllc-metacontract`.

## What the stage produces

The envelope carries the feasibility read; the payload carries the scientific detail behind it. Hold these true as you fill them:

- **Interleave framing and EDA in short cycles**, each driven by a question that can change understanding, feasibility, or the decision. Skip exhaustive documentary framing and generic lake profiling; a question that moves nothing is not worth a cycle.
- **Check critical sources proportionally**: existence, access, meaning, ownership, grain, keys, coverage, relatability, and the quality that would change feasibility. A PRD claim that a source is available is a hypothesis to verify, not evidence that stands in for the check.
- **Carry target, horizon, grain, and evaluation as candidates**, proposed and never declared accepted here — fixing them is a later stage's work. Classify each premature solution the PRD already proposed as a `restriction`, `hypothesis`, `preference`, `dependency`, or `proposal incompatible with the evidence`.
- **State a feasibility assessment**, one of `viable`, `viable con condiciones`, `no viable`, or `inconclusa`, as the payload's headline alongside the envelope's prose conclusion.

## What to do

Follow the metacontract's work loop (orientar → explicitar el objetivo inmediato → ejecutar → presentar evidencia e interpretación → decidir → registrar → recomendar). The steps below are this stage's specialization:

1. Orient: run `mllc-core inspect`. Confirm the intake result's selection is `aceptado` or `vigente`; if not, tell the Data Scientist intake must close first and stop. Note the intake result's `result_id` — this stage declares it in `depends_on`. State the immediate objective (investigate feasibility and candidate sources) in one line and start.
2. Compose the engineered context and run the bound skill:
   ```
   mllc-core compose-context --stage understand --config-dir .claude --artifact-root mllc-artifacts
   ```
   This hands over the authority order, the result envelope, the effective golden rules, the upstream intake result, and the current-state projection. Its `binding` names the stage's bound skill — the nuclear investigation skill — and its `artifact_location.stage_dir` is where that skill writes its investigation, as the `mllc-operations` protocol describes. Load that skill and do its work aligned to the context: run the interleaved framing-and-EDA cycles, check the critical sources proportionally, and assemble the result — a conclusion on feasibility, the evidence behind it, assumptions, limitations, and open unknowns in the envelope, with the feasibility assessment, candidate sources, candidate target/horizon/grain/evaluation, and the classified premature solutions riding as payload. Stay interruptible: if the Data Scientist questions a source, a candidate, or an assumption, follow that before continuing.
3. Read the current `last_seq` from `mllc-core inspect`, then record it:
   ```
   mllc-core record-result --stage understand --config-dir .claude --artifact-root mllc-artifacts --content '<json content>' --artifact-refs '<json refs>' --depends-on '["<intake_result_id>"]' --expected-last-seq <seq>
   ```
4. If this stage's golden-rule resolution point applies (see Contract), run the check and record it with `mllc-core evaluate-golden-rule` before asking to close; the `mllc-operations` protocol covers the arguments and how a blocking outcome holds the stage open until the Data Scientist resolves it. With no applicable rule, skip this.
5. Present evidence and interpretation: show the Data Scientist the recorded content — the feasibility assessment, the sources behind it, and the open ambiguities — and ask them to decide. Their choices:
   - **continuar investigando** — the read is not settled; stay in the loop. Repeat from step 2 on the next question. No decision is recorded.
   - **avanzar** — feasibility is established; record `aceptar`.
   - **avanzar con condiciones** — feasibility holds under stated conditions; record `aceptar-condicionalmente`.
   - **reformular** — the frame itself was wrong; record `devolver`, then record a fresh result as a new version. The journal keeps the prior framing and its evidence; the new one does not erase it. Repeat from step 2.
   - **detener como no viable** — the problem is not answerable with the data at hand; record `descartar`.
   - **dejar inconclusa** — the evidence cannot settle feasibility now; leave the result recorded with its `inconclusa` assessment and record no closing decision, so the stage stays open to resume later.

   Do not proceed without an explicit answer, and never close the stage yourself.
6. Record the decision when one is owed. Read the current `last_seq`, then:
   ```
   mllc-core decide --result-id <result_id> --decision <aceptar|aceptar-condicionalmente|devolver|descartar> --decided-by data_scientist --expected-last-seq <seq>
   ```
7. Recommend: on `avanzar` or `avanzar con condiciones`, tell the Data Scientist this stage is done and recommend `/mllc-observe` next, or run `/mllc` to confirm. On the other outcomes, state where the stage stands and what the next cycle or reframing would investigate.
