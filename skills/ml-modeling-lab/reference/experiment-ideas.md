# Experiment ideas — living catalog

Append-only catalog: when an experienced data scientist leaves a good practice or an idea that
worked (or failed, and why), add a new row with the context for when it applies. Old entries are
never deleted; an idea that stops being relevant gets flagged, not removed.

Ordered by increasing complexity over the baseline — this is not a mandatory checklist to run in
order, it's a menu for when the user has no concrete idea of what to try next. Which rung to climb
always needs evidence from the previous experiment, never "because it's next on the list".

| Idea | When it applies | Note |
|---|---|---|
| Predictive feature selection | The first real model already runs; many features with ~0 importance or correlated with each other | Dropping non-contributing features before adding new ones simplifies the rest of the loop; run it through §6 of `SKILL.md`, never by hand on the full training set |
| Regularization (L1/L2, tree depth/leaves) | Large train/val gap (see `diagnostics.md`) | Try one bounded manual change first; once it looks promising, automate the search with Optuna (§5 of `SKILL.md`, [optuna.md](optuna.md)) instead of hand-sweeping more values |
| Try another model family | The current leader has stalled across several experiments in the same family | No free lunch: try 2–3 distinct families (e.g. linear, trees, boosting) before settling on one — not just the family that "generally performs best" |
| Imbalance treatment (class weights, resampling) | Heavily imbalanced classes, the primary metric already accounts for it, but the model still skews to the majority | Try class weights before resampling — resampling changes the real distribution and can introduce its own bias |
| Target transformation (log, Box-Cox) | Regression with a heavily skewed target (long tails) | Revert the transformation before reporting the metric in the business's original unit |
| Simple ensemble/stacking (2–3 already-tried models) | 2+ models from distinct families with similar performance and weakly correlated errors | Only if the gain justifies the extra operational complexity — document the trade-off in `RESULT.md` |
| Probability calibration | The consumer uses the raw score directly (see `metrics.md` § Calibration) and the model isn't calibrated | Isotonic or Platt scaling on a separate calibration split, not on val |
| Decision threshold tuning | The spec sets an operating threshold and FP cost ≠ FN cost | Pick the threshold by optimizing the real business metric, not the default 0.5 |
| Segment error analysis → new feature | Error concentrated in a segment (see `diagnostics.md`) | The finding goes back as a feature request for the features stage, rather than being solved by forcing the current model |

## Out of scope for this catalog

- Automatic hyperparameter search (grid/random/Bayesian) — use Optuna, not this loop.
- Complex architectures (deep learning, AutoML) without evidence that the earlier rungs fall
  short — climbing a complexity rung without that concrete reason isn't an experiment idea, it's
  marrying a tool.
