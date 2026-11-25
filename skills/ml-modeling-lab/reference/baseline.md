# Baseline — selection criteria

No baseline, no "improvement": every later experiment's metric reads as a delta against this
number, never in the abstract.

**A model earns its complexity.** If a hand-built rule — no learning, no estimated parameters,
just an if/else a human could write on a whiteboard — matches the ML model on the primary metric,
the ML model has no reason to exist: it costs more to maintain, retrain, and explain for zero
gain. This is the strongest baseline in the table below, and the one most often skipped because
it feels "too simple to bother running".

## Naive baseline, by problem type

Three flavors, not mutually exclusive — run every one that applies and let all of them stand as
rows in `LEADERBOARD.md`, not just whichever is easiest:

1. **Statistical naive** — zero domain knowledge, just the label's distribution (table below).
2. **Rule-based baseline** — a simple heuristic built from 1-2 strong features and domain
   knowledge (e.g. "flag as high-risk if `days_since_last_payment > 90`"), whether or not it's
   already running anywhere. If nobody has proposed one yet, propose it yourself before jumping to
   ML — the spec's problem type and the EDA's strongest features are usually enough to sketch one.
3. **Business heuristic already in production** — the current rule or legacy score, if one
   exists. It's what the model actually has to beat operationally, not just statistically.

| Problem type | Statistical naive |
|---|---|
| Binary/multiclass classification | Always predict train's majority class. |
| Regression | Predict train's target mean or median (median if there are strong outliers). |
| Ranking | Global popularity/recency ordering, no personalization. |
| Time series | Naive (last observed value) or seasonal naive (same period last cycle) — whichever fits the seasonality found in the EDA. |

The rule-based and production-heuristic flavors are usually the real floor to beat, not the
statistical naive — a model that only clears the statistical naive hasn't proven anything yet.

## First real model — untuned

"Simple" is not a synonym for "linear model". The real criterion is: the model that requires the
fewest design decisions before producing a number.

- If features have missing values and the algorithm handles them natively (LightGBM, XGBoost,
  CatBoost, `sklearn` `DecisionTree`/ensembles 1.3+), run it with default hyperparameters. It
  skips imputation and gives an honest read of how much the features contribute as-is.
- If there are no missing values, or the algorithm doesn't support them, a linear/logistic model
  with default regularization is an equally valid baseline and more interpretable — useful if the
  spec calls for interpretability.
- Don't do feature selection or tuning at this step — the goal is a quick reference number, not
  the best possible model. That comes in later experiments, measured against this floor.

## Sign the baseline was picked wrong

If the statistical naive and the first real model land on practically the same primary-metric
result, suspect the features (not carrying signal, or a universe/target problem) before assuming
"the problem is just this hard". Document it as a finding in `RESULT.md`, don't let it pass
silently.

## When the rule wins

If the rule-based baseline matches or beats every ML experiment tried so far on the primary
metric, that's not a failed experiment — it's the answer. Record it as the current leader in
`LEADERBOARD.md` and say so explicitly to the user: recommend shipping the rule instead of the
model. Don't keep climbing the complexity ladder ("Guiding the user" in `SKILL.md`) hoping a fancier model will
eventually clear a bar the simplest option already clears for free.
