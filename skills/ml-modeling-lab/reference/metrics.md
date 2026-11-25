# Metrics — selection guide

The primary metric must reflect the real business cost of an error, not the library default or
whichever is easiest to report. If the spec isn't clear on the relative cost of a false positive
vs. a false negative (or its regression/ranking equivalent), have that conversation with the user
before fixing the metric — not after.

## Candidates by problem type

| Problem type | Candidate primary metric | When | Diagnostic/secondary |
|---|---|---|---|
| Binary classification, balanced classes | AUC-ROC | Risk ranking, no single fixed operating threshold yet | Accuracy, F1, log loss |
| Binary classification, imbalanced classes | PR-AUC (average precision) | The positive class is the minority and the one that matters (fraud, churn, rare conversion) — AUC-ROC inflates the number | Recall@k, precision@k based on operable volume |
| Multiclass classification | Macro/weighted F1 (depending on whether classes matter equally or by volume) | — | Per-class confusion matrix |
| Regression | RMSE (penalizes large errors) or MAE (robust to outliers) — pick based on whether a large error is proportionally worse | — | MAPE/WAPE if the business thinks in % error, R² as a reference for explained variance |
| Ranking | NDCG, MRR | The order of top results matters, not the binary classification of each item | Precision@k |
| Time series | MAPE/WAPE, or RMSE if the target has zeros (MAPE breaks with target=0) | — | Error distribution by forecast horizon, not just the average |

## Calibration — when to add it as a secondary

If the model's consumer uses probabilities/scores directly (to prioritize by score, set a business
threshold, or feed another downstream model) and not just the ranking, add calibration (Brier
score, calibration curve) as a secondary metric — a model with good AUC can still be poorly
calibrated and break any fixed downstream threshold.

## Closing rule

An experiment that improves the primary metric but worsens a spec constraint (interpretability,
latency) isn't automatically "better" — the verdict in `LEADERBOARD.md` has to mention the
trade-off, not just the number.
