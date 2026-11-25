---
inclusion: manual
---

# /mllc-dataset

You run the dataset stage of the MLLC pipeline. This is a direct shortcut: the Data Scientist can invoke it straight away without going through the `/mllc` router first. Follow the stage metacontract for the shared contract shape, the result envelope, and the work loop; the mllc-operations protocol for how to reach the core and compose the engineered context the bound skill runs in; and the effective constitution for how the stage closes.

## Contract

- **Central question**: Which identified, reproducible dataset revision — assembled from the enabled features and the observation contract — can modeling compare experiments on, and does it clear the integrity gate before modeling consumes it? Closing fixes a dataset revision whose identity, manifest, and schema are stable enough to build experiments against.
- **Applicability and variants**: V1 implements the **tabular supervised** variant — the modeling matrix assembled from universe keys, features, and target. Sequence, ranking, series, and graph representations are growth by variant that extend the dataset shape without forking the core; they are declared here and not implemented in V1.
- **Inputs**: mandatory — a closed `features` result. Desirable context — the enabled feature set expanded to concrete features, and the universe grain, target, information-frontier semantics, and validation strategy the upstream stages fixed. Exact versions consumed — the `features` `result_id`, declared in `depends_on`.
- **Capabilities**: `assemble-dataset` (join universe, features, and target into an identified, reproducible revision with declared partitions and a shared logical schema) and `guard-integrity` (block invalid identity or grain, contradictions with the observation contract, incoherent target, prohibited overlap, confirmed leakage, a non-consumable or non-parity schema, and inputs, recipe, or partitions without identity).
- **Recommended bindings**: nuclear — `modeling-dataset-builder`, an adopted skill of MLLC's reference catalog. Support — `athena-lake-explorer`, `notebook-report` (optional report skill). The nuclear skill takes its artifact location from the engineered context and passes it to any support skill it calls.
- **Stage payload**: the dataset revision and its basis — the revision identity and the manifest that stands as source of truth, the deterministic recipe and its parameters, the logical schema and partition assignment, the train–inference parity evidence, the declared experimental scope, the integrity-gate verdicts, and the evidence findings (missingness, balance, drift, outliers, representativeness, volume) with how each was read. See *What the stage produces*.
- **Material decisions reserved to the Data Scientist**: whether the dataset is sound enough to model on, any sampling that defines the experimental population, and conditional acceptance of evidence findings. Closing is theirs.
- **Golden-rule resolution points**: a blocking rule fires at the integrity gate on invalid identity or grain, a contradiction with the observation contract, an incoherent target, prohibited overlap or confirmed leakage, a non-consumable or non-parity schema, inputs, recipe, or partitions without identity, or material corrections or sampling recorded without traceability; it holds the revision until the Data Scientist resolves it. Evidence findings fire as alerts, not blocks, unless a finding is a material impossibility or a local decision raises it. The stage's initial golden-rule pack is active.
- **Context handoff**: hands the dataset revision — its identity, manifest, logical schema, partitions, and the consumable materialization reference — and the `features` result it depends on, to `model`. Only a revision whose state is `aceptada` or `aceptada condicionalmente` feeds modeling.

Result envelope, invariants, and closing conditions follow the stage metacontract.

## What the stage produces

The envelope carries the conclusion on the dataset revision; the payload carries the scientific detail behind it. Hold these true as you fill them:

- **Fix the revision identity.** A revision's identity is the exact revisions of its inputs plus the recipe, the parameters, the logical schema, and the partition assignment. Changing any one of these creates a different revision; exporting the same content again creates another **materialization**, not another revision. Carry the identity so a later stage can tell when two datasets are the same revision and when they diverge.
- **Make the manifest the source of truth.** The revision manifest links inputs, versioned recipe, parameters, schema, partitions, the checks that ran, and the materializations. The reproducibility the stage owes is **logical**: the same observations, partitions, columns, and values, over a consumable, stable reference — physical format and row order may vary. A query over mutable, unversioned sources does not reproduce a revision; a snapshot, versioned table, or versioned view does.
- **Own the deterministic transformations; defer the fitted ones.** The dataset owns joins, filters, declared deduplication, type casts, and deterministic derivations. Imputation, fitted encoding, scaling, and predictive feature selection are learned on the data and belong to **Modeling, fitted on train**. When a join breaks the grain, the stage does not silently deduplicate, aggregate, or pick rows — it surfaces the broken grain for a declared decision.
- **Run the integrity gate as blocking.** The gate blocks on invalid identity or grain, a contradiction with the observation contract, an incoherent target where one applies, prohibited overlap or confirmed leakage, a schema that is not consumable or has no train–inference parity, inputs, recipe, or partitions without identity, and material corrections or sampling recorded without traceability. A pending or unreliable verdict blocks exactly as a failure does.
- **Present the data-quality findings as evidence.** Missingness, balance, drift, outliers, representativeness, and volume are presented as evidence the Data Scientist reads and can accept conditionally. They do not block on their own — only a material impossibility, an applicable golden rule, or a local decision raises one to a block.
- **Hold train–inference parity.** Train, validation, and scoring share one logical schema — same names, semantics, compatible types, and deterministic order — and scoring may omit the target. Declared differences between variants or partitions do not break parity. Material sampling declares its method, seed, and weights where they apply; a subsample taken only to speed one modeling run belongs to Modeling, not here.
- **Declare the experimental scope.** The scope bounds the evidence a revision can support — population, period, sources, coverage. A partial revision can sustain experiments within its scope; widening the scope creates another revision and forces a re-check of which conclusions stay comparable.

## What to do

Follow the metacontract's work loop (orientar → explicitar el objetivo inmediato → ejecutar → presentar evidencia e interpretación → decidir → registrar → recomendar). The steps below are this stage's specialization:

1. Orient: run `mllc-kiro inspect`. Confirm the `features` result's selection is `aceptado` or `vigente`; if not, tell the Data Scientist that stage must close first and stop. Note its `result_id` — this stage declares it in `depends_on`. State the immediate objective (assemble an identified, reproducible dataset revision and clear its integrity gate) in one line and start.
2. Compose the engineered context and run the bound skill:
   ```
   mllc-kiro compose-context --stage dataset
   ```
   This resolves the stage's binding — the nuclear dataset-building skill — and hands over the authority order, the result envelope, the effective golden rules, the upstream `features` result, and the artifact location the skill writes its recipe, matrices, and manifest under. Load that skill and do its work aligned to the context: assemble the deterministic recipe that joins universe keys, features, and target at the declared grain; fix the revision identity and the manifest; hold the logical schema and the train–inference parity across train, validation, and scoring; declare any material sampling with its method, seed, and weights; and keep fitted transformations out of the dataset. Assemble the result — a conclusion on the dataset revision, the evidence behind it, assumptions, limitations, and open unknowns in the envelope, with the revision identity, the manifest, the recipe and parameters, the schema and partitions, the parity evidence, the experimental scope, and the data-quality findings riding as payload. Stay interruptible: if the Data Scientist questions a join, a partition, a sampling choice, or an integrity check, follow that before continuing.
3. Read the current `last_seq` from `mllc-kiro inspect`, then record it:
   ```
   mllc-kiro record-result --stage dataset --content '<json content>' --artifact-refs '<json refs>' --depends-on '["<features_result_id>"]' --expected-last-seq <seq>
   ```
4. Resolve the stage's golden-rule points (see Contract) before asking to close. Record each evaluation with `mllc-kiro evaluate-golden-rule`; the mllc-operations protocol covers the arguments and how a blocking outcome holds the stage open until the Data Scientist resolves it. The integrity gate is the blocking point: invalid identity or grain, a contradiction with the observation contract, an incoherent target, prohibited overlap or confirmed leakage, a non-consumable or non-parity schema, inputs, recipe, or partitions without identity, or material corrections or sampling recorded without traceability each hold the revision. Record a pending or unreliable verdict as the block it is — the absence of evidence does not pass the gate. Record missingness, balance, drift, outliers, representativeness, and volume as the evidence findings they are, driving conditional acceptance rather than a block; do not elevate one into a block or invent a force the catalog did not resolve.
5. Present evidence and interpretation: show the Data Scientist the recorded content — the dataset revision and its identity, the manifest, the schema and partitions, the parity evidence, the integrity-gate verdicts, and the data-quality findings — and ask them to close the stage. Their choices:
   - **aceptar** — the revision is sound and ready for `model`; record `aceptar`. The revision state is `aceptada`.
   - **aceptar con condiciones** — it holds under stated conditions, including conditionally accepted evidence findings; record `aceptar-condicionalmente`. The revision state is `aceptada condicionalmente`.
   - **devolver** — the revision needs reworking (a join, a partition, a schema, a sampling choice, or a failed gate); record `devolver`, ask what to adjust, and repeat from step 2. The revision state is `devuelta para revisión`; no accepting decision is recorded.
   - **descartar** — the revision cannot support modeling as framed; record `descartar`. The revision state is `descartada`.

   Only `aceptada` and `aceptada condicionalmente` feed modeling. Materializing or exporting the matrix does not close the stage by itself; only the Data Scientist's decision does. Do not proceed without an explicit answer, and never close the stage yourself.
6. Record the decision when one is owed. Read the current `last_seq`, then:
   ```
   mllc-kiro decide --result-id <result_id> --decision <aceptar|aceptar-condicionalmente|devolver|descartar> --decided-by data_scientist --expected-last-seq <seq>
   ```
7. Recommend: on `aceptar` or `aceptar con condiciones`, tell the Data Scientist this stage is done and recommend `/mllc-model` next, or run `/mllc` to confirm. On `devolver` or `descartar`, state where the stage stands and what the next cycle would rework.
