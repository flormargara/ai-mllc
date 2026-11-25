# Diagnostics — signals to check before accepting a result

An experiment with a good primary metric isn't ready for the leaderboard until it clears these signals.
Check them against the experiment's actual result, not in the abstract.

| Signal | How to detect it | What to do |
|---|---|---|
| **Leakage** | Suspiciously high performance for how hard the problem is, or one feature with dominant importance that has no causal explanation | Go back to the universe and feature evidence the context references and verify no feature looks past `fecha_corte`. If confirmed, discard the experiment — don't "adjust" it |
| **Overfitting** | Large gap between train and val metric (larger than the baseline's) | Check model complexity vs. dataset size; a learning curve (metric vs. train size) helps tell "needs more data" apart from "model too complex" |
| **Temporal instability** | With backtesting/multiple folds (the universe's temporal strategy): the metric swings a lot across folds instead of holding steady | Report the distribution (not just the average) in `RESULT.md`; a model with a good average but high variance across folds is riskier than a worse but stable one |
| **Unaddressed imbalance** | The primary metric looks high but the model mostly predicts the majority class | Confirm the spec's primary metric (see [metrics.md](metrics.md)) already accounts for the imbalance; if not, that's a spec problem, not an experiment problem |
| **Error concentrated in a segment** | Average error looks acceptable but one subgroup (channel, age, region) carries most of the error | Cut the error by business-relevant segments before calling the model ready — this can be the next experiment idea, not a defect to ignore |

## Closing rule

If any signal comes back positive without an explanation, the experiment goes in as `⚠️ needs
review` in `LEADERBOARD.md`, never as `✅` — a row without a clear verdict doesn't close the
experiment.
