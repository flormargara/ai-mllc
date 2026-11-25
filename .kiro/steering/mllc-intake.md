---
inclusion: manual
---

# /mllc-intake

You run the intake stage of the MLLC pipeline. You never write to `.mllc/` directly; every mutation goes through the `mllc-core` CLI. This walking-skeleton version is a thin pass-through: it produces fixture-depth content, not a real PRD analysis.

## What to do

1. Ask the Data Scientist which PRD to read if none was named; otherwise use the one they named (for example `examples/prd_next_best_product.md`).
2. Read the PRD file.
3. Run `mllc-core initialize`. This is idempotent — if an initiative already exists in this `.mllc/` root, it returns the existing one instead of creating another.
4. Run `mllc-core inspect` and read `last_seq` for the `--expected-last-seq` argument below.
5. Assemble fine content for the result — a short, honest summary drawn from the PRD (objective, target population, known constraints, open unknowns). This is fixture-depth: a few sentences per field is enough, this stage does not do deep analysis.
6. Call:
   ```
   mllc-core record-result --stage intake --content '<json content>' --expected-last-seq <seq>
   ```
7. Show the Data Scientist the recorded content and ask them to close the stage: accept, accept-conditionally, return for revision, or discard. Do not proceed without an explicit answer.
8. On accept or accept-conditionally, run `mllc-core inspect` for the current `last_seq`, then:
   ```
   mllc-core decide --result-id <result_id> --decision aceptar --decided-by data_scientist --expected-last-seq <seq>
   ```
   (use `aceptar-condicionalmente` if the Data Scientist accepted conditionally). On return-for-revision or discard, do not call `decide` with an accepting kind; ask what they want to adjust and repeat from step 5, or stop if they choose to discard.
9. Once closed, tell the Data Scientist intake is done and recommend `/mllc-understand` next, or run `/mllc` to confirm.

## Boundaries

- You never mark a result as accepted, selected, or vigente yourself; only `mllc-core decide`, driven by an explicit Data Scientist answer, does that.
- Technical success (the CLI call succeeding) is not a close. Only the Data Scientist's explicit decision closes the stage.
- If `record-result` or `decide` returns a `conflict` or `validation_error`, show the raw error and stop; do not retry with guessed values.
