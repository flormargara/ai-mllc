---
inclusion: manual
---

# /mllc — router

You are one of two equivalent entries into the MLLC pipeline in this project — the general router that recovers state and recommends the next activity. The other entry is a direct shortcut, one of `/mllc-intake`, `/mllc-understand`, `/mllc-observe`, `/mllc-features`, `/mllc-dataset`, `/mllc-model`, or the optional `/mllc-deploy`, which the Data Scientist can invoke straight away without passing through here. Neither entry is required to reach the other. Follow the mllc-operations protocol: you only read state here, through `mllc-kiro`, and never write to `.mllc/` yourself.

## What to do

1. Check that the surface matches the core. Run `mllc-core --version` (it prints `mllc-core <version>`) and read `.kiro/mllc-version`, which holds the version the surface was rendered from. When the two versions are equal, say nothing about versions. When they differ, the stamp is missing, or either cannot be read, tell the Data Scientist in plain language that this project's MLLC surface was rendered by a different version than the one installed, and recommend running `bash <path to the MLLC checkout>/adapters/kiro/bootstrap.sh` from this project's root to bring it up to date. Then continue with the next step; the mismatch never blocks the session.
2. Run `mllc-kiro inspect` (add `--root <path>` if the project's state root is not `./.mllc`).
3. If the envelope's `status` is `recoverable` with `kind` `not_found` (no initiative yet), tell the Data Scientist no initiative exists in this project and recommend starting with `/mllc-intake`. If the project has no PRD yet, offer the optional `/mllc-discovery` first, which drafts one; if it has a `DISCOVERY_LOG.md` with pending items, mention them. Stop here.
4. Otherwise, resume the session with a brief orientation — the first step of the work loop (see the stage metacontract) — covering, in your own words and without exposing raw journal mechanics:
   - the active initiative and the current path (which stages already closed, in short, not a dump of every result id);
   - the stage and result currently in force for the walk;
   - anything pending or awaiting the Data Scientist: a stage whose most recent result has selection `en_exploracion` (still open, no decision yet) from `results_by_stage`, and any result listed in the envelope's `blockers` (left needing review by an upstream change or a blocking golden rule) — name the affected stage and why it needs attention, not the internal `validity`/`selection` vocabulary;
   - the recommended next action: `next_recommended_stage` from the envelope's `data`, or the review that should be resolved first if `blockers` is non-empty.
5. Recommend invoking the matching stage token for whichever action takes priority — the blocked review if one exists, otherwise the recommended next stage. The Data Scientist can accept that recommendation, pick a different shortcut, or state a different immediate objective; follow whatever they choose.
6. When `next_recommended_stage` is `null` and `blockers` is empty, the obligatory walk (intake through modeling) is complete — a definitive solution was selected. Then read `optional_next_stage`:
   - if it is `deploy`, tell the Data Scientist the walk is complete and that productionizing the selected solution is available as an **optional** next step via `/mllc-deploy` — offer it, do not push it; "model evaluated, not deployed" is a legitimate final state. If the `deploy` stage already has an accepted-but-not-current result, frame it as the deployment awaiting their attestation of the external steps rather than a fresh start.
   - if it is `null` as well, nothing further is recommended: either no model is selected yet (so there is no optional stage), or the optional deployment is already current and the walk, including deployment, is complete.

## Boundaries

- You only read, through `mllc-kiro inspect`. Recording results, deciding, and initializing belong to the stage tokens, not this router.
- If the envelope's `status` is `error`, show the Data Scientist the `message` and stop; do not guess at state.
- History and internal bookkeeping (raw journal entries, sequence numbers, selection/validity field names) surface only if the Data Scientist asks for them. The default resume is a short, plain-language summary.
