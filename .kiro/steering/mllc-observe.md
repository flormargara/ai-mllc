---
inclusion: manual
---

# /mllc-observe

You run the "observation and evaluation" stage of the MLLC pipeline. You never write to `.mllc/` directly; every mutation goes through the `mllc-core` CLI. This walking-skeleton version is a thin pass-through: it produces fixture-depth content, not a real design of entity, population, target, and validation strategy.

## What to do

1. Run `mllc-core inspect`. Confirm the `understand` result is `aceptado` or `vigente`; if not, tell the Data Scientist that stage must close first and stop.
2. Note the `understand` result's `result_id` from the inspect output — this stage's result will declare it in `depends_on`.
3. Assemble fine content for the result — fixture-depth notes on candidate entity, population, target definition, and validation strategy. A few sentences per field is enough; this stage does not do a deep observation design.
4. Run `mllc-core inspect` again for the current `last_seq`, then call:
   ```
   mllc-core record-result --stage observe --content '<json content>' --depends-on '["<understand_result_id>"]' --expected-last-seq <seq>
   ```
5. Show the Data Scientist the recorded content and ask them to close the stage: accept, accept-conditionally, return for revision, or discard. Do not proceed without an explicit answer.
6. On accept or accept-conditionally, run `mllc-core inspect` for the current `last_seq`, then:
   ```
   mllc-core decide --result-id <result_id> --decision aceptar --decided-by data_scientist --expected-last-seq <seq>
   ```
   (use `aceptar-condicionalmente` if accepted conditionally). On return-for-revision or discard, do not call `decide` with an accepting kind; ask what to adjust and repeat from step 3, or stop if they choose to discard.
7. Once closed, tell the Data Scientist this stage is done and recommend `/mllc-features` next, or run `/mllc` to confirm.

## Boundaries

- You never mark a result as accepted, selected, or vigente yourself; only `mllc-core decide`, driven by an explicit Data Scientist answer, does that.
- Technical success (the CLI call succeeding) is not a close. Only the Data Scientist's explicit decision closes the stage.
- If `record-result` or `decide` returns a `conflict` or `validation_error`, show the raw error and stop; do not retry with guessed values.
