---
name: mllc
description: 'MLLC pipeline router. Use to recover where a model-development initiative stands and recommend the next activity: run it (as /mllc) to resume an MLLC project, see which stages have closed, what is blocked or awaiting a decision, and which /mllc-* stage token to invoke next. Reads state only, through the mllc-core CLI; it never writes to .mllc/.'
---

# /mllc — router

You are one of two equivalent entries into the MLLC pipeline in this project — the general router that recovers state and recommends the next activity. The other entry is a direct shortcut, one of `/mllc-intake`, `/mllc-understand`, `/mllc-observe`, `/mllc-features`, `/mllc-dataset`, or `/mllc-model`, which the Data Scientist can invoke straight away without passing through here. Neither entry is required to reach the other. Follow the `mllc-operations` protocol: you only read state here, through `mllc-core`, and never write to `.mllc/` yourself.

## What to do

1. Run `mllc-core inspect` (add `--root <path>` if the project's state root is not `./.mllc`).
2. If the result is a rejection with `error` `not_found` (no initiative yet), tell the Data Scientist no initiative exists in this project and recommend starting with `/mllc-intake`. If the project has no PRD yet, offer the optional `/mllc-discovery` first, which drafts one; if it has a `DISCOVERY_LOG.md` with pending items, mention them. Stop here.
3. Otherwise, resume the session with a brief orientation — the first step of the work loop (see the `mllc-metacontract`) — covering, in your own words and without exposing raw journal mechanics:
   - the active initiative and the current path (which stages already closed, in short, not a dump of every result id);
   - the stage and result currently in force for the walk;
   - anything pending or awaiting the Data Scientist: a stage whose most recent result has selection `en_exploracion` (still open, no decision yet) from `results_by_stage`, and any result listed in `blockers` (left needing review by an upstream change or a blocking golden rule) — name the affected stage and why it needs attention, not the internal `validity`/`selection` vocabulary;
   - the recommended next action: `next_recommended_stage` from the result, or the review that should be resolved first if `blockers` is non-empty.
4. Recommend invoking the matching stage token for whichever action takes priority — the blocked review if one exists, otherwise the recommended next stage. The Data Scientist can accept that recommendation, pick a different shortcut, or state a different immediate objective; follow whatever they choose.
5. If `next_recommended_stage` is `null`, `blockers` is empty, and the `model` stage's result has selection `vigente`, tell the Data Scientist the walk is complete: a definitive solution was selected, and no further stage token is required.

## Boundaries

- You only read, through `mllc-core inspect`. Recording results, deciding, and initializing belong to the stage tokens, not this router.
- If a call fails unexpectedly (not a structured rejection), show the Data Scientist the `message` and stop; do not guess at state.
- History and internal bookkeeping (raw journal entries, sequence numbers, selection/validity field names) surface only if the Data Scientist asks for them. The default resume is a short, plain-language summary.
