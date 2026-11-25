---
name: mllc-observe
description: 'Run the observation and evaluation stage of the MLLC pipeline. Use after understand closes to fix a reproducible observation contract: the unit of analysis, eligible population, observation moment, information available at the frontier, the target, and a validation strategy that respects the information frontier. Records the observation contract through mllc-core and hands it to /mllc-features.'
---

# /mllc-observe — observation and evaluation

You run the "observation and evaluation" stage of the MLLC pipeline. This is a direct shortcut: the Data Scientist can invoke it straight away without going through the `/mllc` router first. Follow the `mllc-metacontract` for the shared contract shape, the result envelope, and the work loop; the `mllc-operations` protocol for how to reach the core and compose the engineered context the bound skill runs in; and the effective constitution for how the stage closes.

## Contract

- **Central question**: What is observed, for whom, at what moment, with what information, and how is it evaluated? Closing fixes a reproducible observation contract at the useful level of detail, with explicit unknowns.
- **Applicability and variants**: supervised problems in V1 — the stage fixes a target and estimates out-of-sample performance against it. Unsupervised, ranking, and causal problems are named variants that extend how the outcome and the evaluation are defined; they are growth by variant beyond V1, declared here and not implemented. A variant adds to the universal core below; it never forks it.
- **Inputs**: mandatory — a closed `understand` result. Desirable context — its feasibility read, the candidate sources it surfaced, and the candidate target, horizon, grain, and evaluation it carried as proposals. Exact versions consumed — the `understand` `result_id`, declared in `depends_on`.
- **Capabilities**: `delimit-universe` (eligible entities at cutoffs), `define-target` (event, type, window or horizon, observation rules), and `design-validation` (a validation strategy that respects the information frontier).
- **Recommended bindings**: nuclear — `training-universe-builder`, an adopted skill of MLLC's reference catalog. Support — `athena-lake-explorer`, `notebook-report` (optional report skill). The nuclear skill takes its artifact location from the engineered context and passes it to any support skill it calls.
- **Stage payload**: the observation contract and its basis — the universal core resolved to the useful level of detail, the information-frontier semantics, the chosen validation strategy with the alternatives weighed, any business metrics, and the explicit unknowns and deferred probes. See *What the stage produces*.
- **Material decisions reserved to the Data Scientist**: the target definition, the information-frontier semantics, and the validation strategy. Closing is theirs.
- **Golden-rule resolution points**: a blocking rule may fire on leakage in the target or the split; resolve it before recommending continuation.
- **Context handoff**: hands the universe grain, the target, the information-frontier semantics, and the validation strategy to `features`.

Result envelope, invariants, and closing conditions follow the `mllc-metacontract`.

## What the stage produces

The envelope carries the observation contract; the payload carries the scientific detail behind it. Hold these true as you fill them:

- **Fix the universal core** at the useful level of detail: the **unit of analysis or decision**, the **eligible population**, the **observation moment or event**, the **information legitimately available** at that moment, the **outcome or structure sought**, and a **tentative evaluation approach**. The core does not presuppose supervised learning. In the supervised variant the outcome is a target — event, type, window or horizon, and observation rules — and the evaluation is a temporal validation strategy. Fix what a later stage needs to build against; leave the rest as an explicit unknown rather than a universal checklist.
- **Fix the information-frontier semantics.** When the problem has a time dimension, fix the cutoff date, the historical windows features may read, and the target horizon after the cutoff. When it does not, fix a logical separation that plays the same role — what is known at decision time versus what is the outcome. The stage fixes the semantics; `features` and `dataset` carry the evidence that the work respects it, so observe declares the frontier without proving compliance here.
- **Choose the validation strategy as the Data Scientist's decision.** Explain the alternatives and their risks — holdout temporal, sliding window, expanding window, backtesting / walk-forward — and recommend one, but leave the choice to the Data Scientist rather than imposing a protocol.
- **Keep business metrics optional and honest.** Record business metrics when the initiative carries them, and skip them when it does not. Name a technical metric as what it measures; it never stands in for business impact.
- **Close on sufficient definitions, not on exhaustive proof.** The stage closes when the observation contract is defined well enough for `features` to build against, with the open questions named as explicit unknowns. Coverage probes, a baseline, and decision thresholds are legitimately deferred to later stages; their absence does not hold the stage open.

## What to do

Follow the metacontract's work loop (orientar → explicitar el objetivo inmediato → ejecutar → presentar evidencia e interpretación → decidir → registrar → recomendar). The steps below are this stage's specialization:

1. Orient: run `mllc-core inspect`. Confirm the `understand` result's selection is `aceptado` or `vigente`; if not, tell the Data Scientist that stage must close first and stop. Note its `result_id` — this stage declares it in `depends_on`. State the immediate objective (fix the observation contract: universal core, information frontier, and validation strategy) in one line and start.
2. Compose the engineered context and run the bound skill:
   ```
   mllc-core compose-context --stage observe --config-dir .cursor --artifact-root mllc-artifacts
   ```
   This hands over the authority order, the result envelope, the effective golden rules, the upstream `understand` result, and the current-state projection. Its `binding` names the stage's bound skill — the nuclear universe skill — and its `artifact_location.stage_dir` is where that skill writes its outputs, as the `mllc-operations` protocol describes. Load that skill and do its work aligned to the context: fix the universal core at the useful level of detail, fix the information-frontier semantics, and weigh validation strategies with the Data Scientist. Assemble the result — a conclusion on the observation contract, the evidence behind it, assumptions, limitations, and open unknowns in the envelope, with the universal core, the information-frontier semantics, the chosen validation strategy and the alternatives weighed, and any business metrics riding as payload. Stay interruptible: if the Data Scientist wants to redefine the target, the frontier, or the split mid-stream, follow that before continuing.
3. Read the current `last_seq` from `mllc-core inspect`, then record it:
   ```
   mllc-core record-result --stage observe --config-dir .cursor --artifact-root mllc-artifacts --content '<json content>' --artifact-refs '<json refs>' --depends-on '["<understand_result_id>"]' --expected-last-seq <seq>
   ```
4. If this stage's golden-rule resolution point applies (see Contract), run the check and record it with `mllc-core evaluate-golden-rule` before asking to close; the `mllc-operations` protocol covers the arguments and how a blocking outcome holds the stage open until the Data Scientist resolves it. With no applicable rule, skip this.
5. Present evidence and interpretation: show the Data Scientist the recorded content — the observation contract, the information-frontier semantics, the validation strategy, and the explicit unknowns — and ask them to close the stage. Their choices:
   - **aceptar** — the contract is defined well enough to build against; record `aceptar`.
   - **aceptar con condiciones** — it holds under stated conditions; record `aceptar-condicionalmente`.
   - **devolver** — a definition needs reworking; record `devolver`, ask what to adjust, and repeat from step 2. No accepting decision is recorded.
   - **reformular** — the observation framing itself was wrong; record `devolver`, then record a fresh result as a new version. The journal keeps the prior framing and its evidence; the new one does not erase it. Repeat from step 2.

   The stage closes on sufficient general definitions with explicit unknowns; coverage probes, a baseline, and thresholds are legitimately deferred. Do not proceed without an explicit answer, and never close the stage yourself.
6. Record the decision when one is owed. Read the current `last_seq`, then:
   ```
   mllc-core decide --result-id <result_id> --decision <aceptar|aceptar-condicionalmente|devolver> --decided-by data_scientist --expected-last-seq <seq>
   ```
7. Recommend: on `aceptar` or `aceptar con condiciones`, tell the Data Scientist this stage is done and recommend `/mllc-features` next, or run `/mllc` to confirm. On `devolver` or `reformular`, state where the stage stands and what the next cycle would rework.
