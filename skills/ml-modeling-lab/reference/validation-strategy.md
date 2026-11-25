# Validation strategy — CV taxonomy and leakage pitfalls

This is one level down from the universe's job: it already fixed the temporal split
(holdout/expanding/sliding/backtesting) and produced the untouched arbiter — the val snapshot(s) or
backtesting folds that the universe evidence and the dataset splits carry. This file is about what happens
*inside* the training portion once you have it: how to resample it for a search loop without
quietly leaking into, or overfitting to, that arbiter.

## The golden rule: two different questions need two different sets

"Which config is best?" (many looks, one search loop) and "how good is the best config really?"
(one look, the untouched arbiter) are different questions and must be answered from different
data. Answering both from the same val set means the second answer is contaminated by the first —
every trial that "checked val" nudged the config toward that exact sample, so the final number
overstates real performance. The untouched arbiter gets read once per experiment; the search loop
lives entirely inside train.

## Picking a CV scheme for the search loop

| Scheme | When | Why |
|---|---|---|
| **Plain K-fold** | Rows are i.i.d. at the grain level (each row = a distinct entity, no repeats), dataset small/medium enough that a single split's estimate would be noisy | Default choice when nothing below applies — cheapest to reason about |
| **Stratified K-fold** | Classification with class imbalance | Keeps the class ratio consistent per fold; plain K-fold can starve a fold of the minority class by chance |
| **Group K-fold (by entity id)** | The grain repeats across snapshots (same entity has more than one row — check the universe's grain and whether multiple `fecha_corte` per entity exist) | Mandatory here: a plain/stratified K-fold would put one snapshot of an entity in train and another in the val fold, leaking that entity's identity/behavior — optimistic, not just noisy |
| **Time-aware split inside train (expanding/sliding folds, or K-fold with a purge+embargo gap)** | Temporal structure still matters within train itself, beyond what the outer split already isolated | Mirrors the same fold shapes the universe already defines for the outer split — reuse that skeleton inside train, don't invent a different fold shape for the same problem |
| **Nested CV** (outer loop estimates generalization, inner loop tunes) | Dataset small enough that a single train/val estimate is itself unstable (reruns/different seeds disagree materially), and compute budget allows | Expensive — default to a single reserved-in-train split or plain CV first; escalate only if that instability is actually observed, not preemptively |
| **Single reserved-in-train split, no CV** | Nothing needs many looks yet (no tuning/feature-selection loop running) | Setting up CV machinery with nothing to search is overhead with no payoff |

## Leakage pitfalls specific to CV (distinct from the feature-timing leakage in `diagnostics.md`)

- **Group leakage** — same entity's rows split across train and val fold. Symptom: CV score much
  better than the untouched arbiter's score on the same config. Fix: group K-fold by entity id.
- **Temporal leakage inside a fold** — a "random" K-fold ignores time order even when the outer
  split is temporal, letting a fold's train rows sit chronologically after its val rows. Fix: use
  the time-aware split, or at minimum respect global time order across folds.
- **Peeking leakage** — not a fold-construction bug but a process one: checking the untouched
  arbiter more than once per experiment (e.g. "let me just see how val looks with these three
  configs before picking one") turns it into a second search loop, defeating the golden rule above
  regardless of how correct the CV folds are.

## Recording the decision

Both the untouched arbiter and the chosen search-loop scheme belong in `MODELING_SPEC.md`'s
**Validation/CV scheme** field (see §2 of `SKILL.md`) — every experiment after that point assumes
this scheme without re-litigating it, and changing it later invalidates every prior comparison in
`LEADERBOARD.md`.
