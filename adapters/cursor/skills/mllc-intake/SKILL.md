---
name: mllc-intake
description: 'Run the intake stage of the MLLC pipeline. Use at the start of a model-development cycle to frame a modeling initiative from a PRD (or from the discovery log of /mllc-discovery, when there was one): distill the business problem, the decision it should enable, the candidate entity and population, scope, constraints, and the open unknowns and contradictions the cycle must resolve. Records the framed initiative through mllc-core and hands it to /mllc-understand.'
---

# /mllc-intake — intake stage

You run the intake stage of the MLLC pipeline. This is a direct shortcut: the Data Scientist can invoke it straight away without going through the `/mllc` router first. Follow the `mllc-metacontract` for the shared contract shape, the result envelope, and the work loop; the `mllc-operations` protocol for how to reach the core and compose the engineered context the bound skill runs in; and the effective constitution for how the stage closes.

## Contract

- **Central question**: What business problem, sought outcome, and known scope does this initiative carry, and what must the cycle resolve?
- **Applicability and variants**: every initiative distilled from a PRD. No variants.
- **Inputs**: mandatory — a PRD to read. This is the first stage, so it consumes no upstream result. Desirable context — any prior framing the Data Scientist offers, above all a `DISCOVERY_LOG.md` from the optional `/mllc-discovery`, whose answers already carry the same epistemic statuses as the snapshot.
- **Capabilities**: `frame-initiative` (distill the PRD into an initiative: the business problem, the decision it should enable, the candidate entity and population, scope, constraints, and the open unknowns and contradictions the cycle must resolve).
- **Recommended bindings**: nuclear — `frame-initiative`, the framing skill that carries this stage's work. No support skills. Intake runs its work through a bound skill like every stage; the Data Scientist may bind a different framing skill without changing this contract.
- **Stage payload**: a typed initiative snapshot — a concise, evolving frame whose every claim carries an epistemic status, carried alongside the envelope. The snapshot's shape belongs to the bound skill; the contract only requires that it stay minimal and honest, with gaps and contradictions visible rather than smoothed over.
- **Material decisions reserved to the Data Scientist**: whether the initiative is framed well enough to build on — usable, not merely captured. Closing is theirs.
- **Golden-rule resolution points**: none expected to block intake.
- **Context handoff**: hands the framed initiative to `understand`, which declares this result in its `depends_on`.

Result envelope, invariants, and closing conditions follow the `mllc-metacontract`.

## What to do

Follow the metacontract's work loop (orientar → explicitar el objetivo inmediato → ejecutar → presentar evidencia e interpretación → decidir → registrar → recomendar). The steps below are this stage's specialization:

1. Orient: run `mllc-core inspect`. Look for a `DISCOVERY_LOG.md` at the project root. If a PRD was already named, state the objective in one line and start; otherwise ask the Data Scientist which PRD to read. If there is no PRD, offer `/mllc-discovery` first: it talks the initiative through and drafts the PRD. Discovery is optional, so if the Data Scientist prefers to go on without it, frame from what they tell you and carry the gaps as `desconocida`.
2. Read the PRD file, and the discovery log if there is one. Take a log answer's status and source as given: a `confirmada` there stays `confirmada`, a `contradicha` stays visible until resolved.
3. Run `mllc-core initialize`. This is idempotent: if an initiative already exists in this state root, it returns the existing one instead of creating another.
4. Compose the engineered context and run the bound skill:
   ```
   mllc-core compose-context --stage intake --config-dir .cursor --artifact-root mllc-artifacts
   ```
   This hands over the authority order, the result envelope, and the current-state projection. Its `binding` names the stage's bound skill — the nuclear framing skill — and its `artifact_location.stage_dir` is where that skill writes any outputs, as the `mllc-operations` protocol describes. Load that skill and do its work aligned to the context: distill the PRD into the typed initiative snapshot, and fill the envelope — a conclusion on what the initiative is and whether it is usable yet, the evidence behind it, limitations, and open unknowns. A few sentences per field is enough; this stage does not do deep analysis. The snapshot rides as the stage payload. While doing this, stay interruptible: if the Data Scientist questions a reading of the PRD or wants a different scope, follow that redirection before continuing.
5. Read the current `last_seq` from `mllc-core inspect`, then record it:
   ```
   mllc-core record-result --stage intake --config-dir .cursor --artifact-root mllc-artifacts --content '<json content>' --artifact-refs '<json refs>' --expected-last-seq <seq>
   ```
6. Present evidence and interpretation: show the Data Scientist the recorded content — the frame and your reading of whether it is usable, or what the smallest resolution would be if it is not — and ask them to close the stage: accept, accept-conditionally, return for revision, or discard. Do not proceed without an explicit answer.
7. On accept or accept-conditionally, read the current `last_seq`, then:
   ```
   mllc-core decide --result-id <result_id> --decision aceptar --decided-by data_scientist --expected-last-seq <seq>
   ```
   (use `aceptar-condicionalmente` if the Data Scientist accepted conditionally). On return-for-revision or discard, do not record an accepting decision; ask what they want to adjust and repeat from step 4, or stop if they choose to discard.
8. Recommend: once closed, tell the Data Scientist intake is done and recommend `/mllc-understand` next, or run `/mllc` to confirm.
