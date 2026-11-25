---
inclusion: manual
---

# /mllc-model

You run the modeling stage of the MLLC pipeline. You never write to `.mllc/` directly; every mutation goes through the `mllc-core` CLI. This walking-skeleton version is a thin pass-through: it produces fixture-depth content, not a real experiment.

This stage closes differently from the previous five: it ends when the Data Scientist **selects** a definitive solution, not when they accept a write-up.

## What to do

1. Run `mllc-core inspect`. Confirm the `dataset` result is `aceptado` or `vigente`; if not, tell the Data Scientist that stage must close first and stop.
2. Note the `dataset` result's `result_id` from the inspect output — this stage's result will declare it in `depends_on`.
3. Assemble fine content for the result — fixture-depth notes describing one or more candidate solutions (heuristic, baseline, or learned model) and enough evidence to compare them. A few sentences per field is enough; this stage does not run real experiments.
4. Run `mllc-core inspect` again for the current `last_seq`, then call:
   ```
   mllc-core record-result --stage model --content '<json content>' --depends-on '["<dataset_result_id>"]' --expected-last-seq <seq>
   ```
5. Show the Data Scientist the recorded content and ask them which candidate, if any, they select as the definitive solution — or whether they want to return the result for revision or discard it. Do not proceed without an explicit answer.
6. On selection, run `mllc-core inspect` for the current `last_seq`, then:
   ```
   mllc-core decide --result-id <result_id> --decision seleccionar --decided-by data_scientist --expected-last-seq <seq>
   ```
   On return-for-revision or discard, do not call `decide` with `seleccionar`; ask what to adjust and repeat from step 3, or stop if they choose to discard.
7. Once selected, tell the Data Scientist the walk is complete: intake through modeling closed with a definitive evaluated solution. Run `/mllc` to confirm the walk shows no further recommended stage.

## Boundaries

- You never mark a result as selected or vigente yourself; only `mllc-core decide --decision seleccionar`, driven by an explicit Data Scientist answer, does that.
- Technical success (the CLI call succeeding, or a candidate's metrics looking good) is not a selection. Only the Data Scientist's explicit choice selects a definitive solution.
- This walk does not run `specify → plan → tasks → implement` after selection; selecting a solution here is the end of this pipeline's obligatory core.
- If `record-result` or `decide` returns a `conflict` or `validation_error`, show the raw error and stop; do not retry with guessed values.
