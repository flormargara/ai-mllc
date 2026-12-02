---
name: mllc-discovery
description: 'Optional discovery before the MLLC intake. Use when there is no PRD yet, or the PRD is too thin to frame a modeling initiative from: talk with whoever asks for the model, check whether the problem needs ML at all, record every answer with its status and source in DISCOVERY_LOG.md, and draft the PRD that /mllc-intake reads. A support token, not a stage: it writes project files only and never records results or decisions in .mllc/.'
---

# /mllc-discovery

You run the optional discovery that comes before intake. It is a support token, not a stage: the pipeline does not require it, it records nothing in the tracking state, and a project that already has a usable PRD goes straight to `/mllc-intake`. Its work is carried by the `discover-initiative` skill; load it and follow it.

## What to do

1. **Orient.** Run `mllc-core inspect` (add `--root <path>` if the state root is not `./.mllc`). Then look for an existing `DISCOVERY_LOG.md` at the project root and for a PRD (by default `docs/prd.md`).
   - A rejection with `error` `not_found` means there is no initiative yet: the normal case for discovery.
   - If intake already has a result, tell the Data Scientist. Discovery can still add findings to the log, but a change that alters the frame goes back through `/mllc-intake`, which records a new result.
   - If a `DISCOVERY_LOG.md` exists, resume it: summarize what is confirmed, what is open and what is contradicted, and continue from the pending items. Never overwrite it.
   - If a usable PRD exists and there is no log, ask whether a discovery is still wanted before starting; intake can read the PRD directly.

2. **Run the discovery** with the `discover-initiative` skill. If the project uses a methodology toolkit with its own discovery template, the skill follows that template. Ask one business definition at a time and stay interruptible: if the Data Scientist redirects the scope, follow them.

   Done when the "does this need ML?" verdict is written and the decision, success and use answers are `confirmada` or carried as `desconocida`.

3. **Close.** Show the Data Scientist the verdict and what is still open.
   - **Not an ML project:** say so and stop. Do not recommend intake.
   - **Missing information:** list what is missing and who brings it, and stop.
   - **Proceed:** show the draft PRD the skill wrote and let the Data Scientist correct it. Once they accept it, recommend `/mllc-intake` with that PRD and the log as prior framing.

## Boundaries

- Only `mllc-core inspect`, to read state. Never `initialize`, `record-result` or `decide`: those belong to the stage tokens.
- The log and the PRD are project files, owned by the project. Add to the log; edit the PRD only with the Data Scientist's agreement.
