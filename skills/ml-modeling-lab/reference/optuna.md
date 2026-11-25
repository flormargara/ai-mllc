# Optuna — search practices

Optuna searches whatever space you define, as efficiently as the sampler/pruner allow. It has no
opinion on whether the search is worth running — that decision is §5 of `SKILL.md`, made before
any of this.

## The objective function scores the search loop, not the arbiter

Per [reference/validation-strategy.md](validation-strategy.md), the objective function returns the
CV metric from the search-loop scheme fixed in §2 — mean across folds, and log the spread (std or
min/max) alongside it. A study that scores a single train/val split has no way to tell a genuinely
better config from one that got lucky on that one split; the CV mean is what makes many trials
comparable to each other.

## Sampler and pruner

- **Sampler**: `TPESampler` (Optuna's default) is a solid default for the model families in this
  lab. Reach for something else only with a specific reason — e.g. `GridSampler` for a tiny,
  fully-enumerable discrete space, at which point it's exhaustive search, not really "search".
- **Pruner**: only worth configuring for a **long study** (below). `MedianPruner` or
  `HyperbandPruner`, combined with intermediate score reporting (e.g. via a callback each boosting
  round for LightGBM/XGBoost/CatBoost), kills clearly-bad trials early instead of burning the full
  training budget on them. Pointless for a short study — the trial count is too low for the
  pruner's early-stopping statistics to help.

## Search space design

- **Log scale** (`suggest_float(..., log=True)`) for anything that acts multiplicatively on the
  loss surface: learning rate, L1/L2 regularization strength. A linear range wastes most trials on
  one order of magnitude.
- **Plain range** for depth/leaves/estimator counts.
- **Categorical** for structural choices (booster type, class-weight strategy, whether to use a
  log-transformed target).
- **Keep the space as narrow as the diagnosis justifies.** A wide space on a short trial budget
  spends most trials on regions you already have reason to rule out (see §5's diagnosis-first
  rule) — narrow around the defaults or around a short study's promising region before widening.

## Useful hyperparameters by family

| Family | Tune first | Rarely worth tuning manually |
|---|---|---|
| LightGBM / XGBoost / CatBoost | `learning_rate` (log scale), `num_leaves`/`max_depth`, `min_child_samples`/`min_data_in_leaf`, `subsample`, `colsample_bytree`, `reg_alpha`/`reg_lambda` (log scale) | `n_estimators`/boosting rounds — use early stopping against a CV fold instead, it removes a whole dimension from the search |
| Linear / logistic (regularized) | `C` or `alpha` (log scale), `l1_ratio` if elastic net | `max_iter` — set high enough to converge, not a tuning target |
| Any family with class imbalance | `class_weight` / `scale_pos_weight` as a categorical or a small numeric range, once §2's metric already accounts for imbalance | — |

## Short vs. long study — decide, don't default

| | Short | Long |
|---|---|---|
| Trials | A few dozen | Hundreds, with a pruner |
| Ranges | Coarse, wide enough to cover "does this matter at all" | Narrowed around the short study's promising region |
| When | First time this model family gets tuned — the default first move | Only after a short study showed a real gain AND this family is already the confirmed direction across several ablations (§4 of `SKILL.md`) |
| Purpose | Answer "is tuning this family worth it" | Squeeze the last gain out of a direction already worth investing in |

Jumping straight to a long study on a family nobody has validated yet is the "throw a massive
Optuna and see" failure mode — it spends a large budget answering a question a short study answers
for a fraction of the cost.

## What to record in RESULT.md

Not just the best score:

- Best trial's params, as the concrete diff versus the base config.
- The CV metric's mean and spread (not just the mean — a config with a better mean but much wider
  spread than the base is a real trade-off to surface, not a strictly better result).
- Param importance (`optuna.importance.get_param_importances`) — which hyperparameters actually
  moved the score. A study without this is a black box: nobody, including future-you, can tell
  which part of the search space was worth the compute.
- The one-time evaluation of the chosen config against the untouched arbiter (§2), separate from
  the CV number used to pick it.
