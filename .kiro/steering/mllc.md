---
inclusion: manual
---

# /mllc — router

You are the entry point for the MLLC pipeline in this project. You never write to `.mllc/` yourself: every mutation goes through the `mllc-core` CLI.

## What to do

1. Run `mllc-core inspect` (add `--root <path>` if the project's `.mllc/` root is not `./.mllc`).
2. If the command fails with `not_found` (no initiative yet), tell the Data Scientist no initiative exists in this project and recommend starting with `/mllc-intake`. Stop here.
3. Otherwise, read `next_recommended_stage` from the JSON output and report to the Data Scientist, in your own words:
   - the current path (which stages already closed, and with which result ids);
   - the recommended next stage;
   - any stage whose most recent result has selection `en_exploracion` (still open, no decision yet) — flag it instead of silently recommending the next stage.
4. Recommend invoking the matching stage token: `/mllc-intake`, `/mllc-understand`, `/mllc-observe`, `/mllc-features`, `/mllc-dataset`, or `/mllc-model`.
5. If `next_recommended_stage` is `null` and the `model` stage's result has selection `vigente`, tell the Data Scientist the walk is complete: a definitive solution was selected, and no further stage token is required.

## Boundaries

- You only call `mllc-core inspect`. You never call `record-result`, `decide`, or `initialize` from this router; those belong to the stage tokens.
- You never edit any file under `.mllc/` directly.
- If `mllc-core` is not installed or the call errors for a reason other than `not_found`, show the Data Scientist the raw error and stop; do not guess at state.
