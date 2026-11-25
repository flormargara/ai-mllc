---
name: ml-modeling-lab
description: >
  Copilot for the ML modeling stage: interrogates the modeling spec, fixes a validation scheme with
  an untouchable arbiter, runs a baseline and ablation experiments as reproducible Python scripts,
  decides when Optuna is the right lever, delegates predictive feature selection to
  feature-selection, and keeps a leaderboard. Use when the Data Scientist wants to define a modeling
  spec, set up validation, run or compare experiments, tune hyperparameters, select features against
  the current leader, or review the current leader against the spec.
disable-model-invocation: true
---

# ML Modeling Lab

Copilot for the **modeling** work: the data scientist brings ideas, this skill implements them as
reproducible scripts, runs them, and records each one so anyone — agent or human — can tell what was
tried, what is implemented and reproducible, and what is still open. It does not invent modeling
ideas on its own (see [Cross-cutting guardrails](#cross-cutting-guardrails)).

The loop is: **spec → validation scheme → baseline → experiment → leaderboard → iterate**, and it
ends by **presenting the leader** against the spec (§8). Iterating never means "start from zero each
time": every new experiment is an **ablation** over an existing one (by default the current
**leader**) — one change, isolated, so the delta is attributable. See §4. Hyperparameter tuning (§5)
and predictive feature selection (§6) are specialized kinds of experiment, not separate phases —
each closes exactly like any other ablation.

**Where you write.** Everything this skill produces goes under the artifact location of the context
(`artifact_location.stage_dir`), called `<location>` below: the spec at `<location>/MODELING_SPEC.md`,
the leaderboard at `<location>/LEADERBOARD.md`, one folder per experiment under
`<location>/experiments/`. Temporaries go to `<location>/scratch/`. Pass the same `<location>` to any
support skill you invoke. Never pick a path of your own and never ask where to save something.

**Scripts and reports.** Every experiment is a `.py` script that reproduces it end to end from the
matrix revision: load, split, fit, score. It fixes its seeds, reads the export locations from the
dataset contract, and runs from the command line with no hidden state, so rerunning it gives the
same numbers and the change between two experiments reads as a diff between two scripts. When a
readable report helps (the baseline, a selection, the leader), invoke **notebook-report** with
`<location>` and the script and output paths; it is optional, never a required output.

---

## 0. Starting point — take the dataset revision from the context

Everything upstream arrives in the context of the stage: the `artifact_refs` groups of the current
path, one per stage, each ref with its `location`, `description` and, when present, `role`. Identify
each file by its description and role, not by its name:

1. **Matrix revision** — the `dataset` group: its `DATASET_CONTRACT.md` (columns and dtypes, rows per
   split, export locations, sampling and seed, gate verdicts) and the exports per split. The dataset
   result's `result_id` plus that contract is the **matrix revision** every experiment names.
2. **Universe** — the `observe` group: target, grain (`<entity>, fecha_corte`), horizon and the
   temporal validation strategy (holdout/expanding/sliding/backtesting) already fixed there. §2 builds
   on that strategy; it never re-decides it.
3. **Features** — the `features` group: which features exist, their design and the basic filtering
   they already went through.
4. **Your own earlier work** — spec, leaderboard and experiments already under `<location>`, or the
   refs of an earlier `model` result.

What the context does not carry, ask MLLC for: `inspect --stage <stage>` returns the full result of a
stage, `inspect --result-id <id>` a specific one (the operations protocol gives the exact command for
your environment). Never search the project for these files. If MLLC has no `dataset` result, there
is no matrix to model yet: say so to the Data Scientist instead of guessing where one "probably" is.

### Completion criterion

Name, with the location the context gave you: the matrix revision (dataset `result_id` and contract),
which split is the validation arbiter, the target and grain, whether a spec exists (yes/no), whether
it already fixes a validation scheme (yes/no), how many experiments exist and which is the current
leader (or "none, starting from zero"). Only then pick the branch: no spec → §1; spec but no
validation scheme → §2; validation scheme set but no baseline → §3; baseline done → §4.

## 1. Spec — interrogate, one piece at a time

Ask one piece at a time, in order, and confirm each answer before moving on. Never fill a piece with
your own "reasonable" guess; if the universe already answers a piece (e.g. problem type), propose it
and confirm — don't reinvent it.

1. **Business objective, in one sentence** — what decision the model supports (e.g. "prioritize
   who to offer product X to").
2. **Problem type** — binary/multiclass classification, regression, ranking, or time series.
   Derive it from the universe's target and confirm — don't ask it cold.
3. **Primary metric** — the one that decides which experiment wins, with its direction. It must
   reflect the real business cost (e.g. cost of a false negative vs. a false positive), not the
   library default. Load [reference/metrics.md](reference/metrics.md) if the user doesn't have a
   clear one.
4. **Secondary/diagnostic metrics** — the ones that don't decide but alert (calibration, temporal
   stability, error by segment).
5. **Definition of "good enough"** — an absolute threshold, or beating a baseline/production model
   by a minimum margin? Without this there is no finish line.
6. **Constraints** — interpretability required, inference latency, available dataset size, model
   families vetoed by the business (if any).

### Completion criterion

All 6 pieces explicitly confirmed by the user and written into
[MODELING_SPEC.md](#modeling_specmd), together with the matrix revision it applies to. Without this,
no later experiment has anything to measure against — don't move to §2 without a closed spec.

## 2. Validation scheme — how every experiment gets measured

Before any number means anything, fix how "train" and "val" actually get computed for the rest of
the lab — every experiment from here on reuses this exact scheme, so changing it later invalidates
every prior comparison. Load [reference/validation-strategy.md](reference/validation-strategy.md)
for the full **cross-validation** taxonomy and the leakage pitfalls specific to it — don't
improvise it.

Two decisions:

1. **Which set is the untouched arbiter.** The universe's strategy and the dataset's splits already
   give you either a fixed val snapshot (holdout/expanding/sliding) or a set of backtesting folds —
   that's the number that crowns a leader. It gets read once per experiment, never more: repeatedly
   checking it while searching for a config is how you silently overfit to it.
2. **What powers the search loop inside train.** Anything that needs many looks at a score before
   landing on one config (hyperparameter search, predictive feature selection) needs its own
   resampling scheme, separate from the arbiter: plain K-fold, stratified K-fold (imbalance), group
   K-fold (mandatory if the grain repeats across snapshots — check whether an entity can appear more
   than once), or a time-aware split mirroring the outer strategy. If nothing needs that many looks
   yet, a single split reserved inside train is enough — don't set up CV machinery nobody will use.

Every experiment script enforces the split mechanically: by default it scores the search loop, and
it touches the arbiter only behind an explicit flag (e.g. `--evaluate-arbiter`) run once per
experiment.

### Completion criterion

Both decisions confirmed by the user and written into `MODELING_SPEC.md`'s **Validation/CV
scheme** field, naming which set is the untouched arbiter and which scheme (if any) powers the
search loop. Without this, §3 (Baseline) has no fixed way to report a number that later
experiments can actually compare against.

## 3. Baseline — the floor before building anything

Hard rule: **no experiment is judged in the abstract** — every one is measured as a delta against
the baseline on the primary metric. A model earns its complexity: if it can't beat a rule a human
could write on a whiteboard, it has no reason to exist. Load
[reference/baseline.md](reference/baseline.md) for the selection criteria per problem type and
for what to do when the rule wins — don't improvise it.

All of these ship as experiment `<location>/experiments/00_baseline/`:

1. **Statistical naive** — the dumbest honest prediction (mean/median/majority class). Measures
   how hard the problem actually is.
2. **Rule-based baseline** — a simple heuristic from 1-2 strong features, whether or not one is
   already running in production. If none exists yet, propose one yourself before jumping to ML.
3. **First real model, untuned** — the simplest one that can use the available features without
   heavy feature engineering. "Simple" is not a synonym for "linear model": an algorithm that
   handles NaNs natively (LightGBM/XGBoost/CatBoost with default hyperparameters) skips
   imputation and is just as valid a starting point as a small tree.

### Completion criterion

All three parts have run from the folder's script — including a rule-based baseline you proposed
yourself if none already existed — the primary metric (and secondaries) computed on the search loop
and once on the arbiter, and row `00` is in [LEADERBOARD.md](#7-leaderboardmd--the-standing-record)
with the result. This is the number everything else is measured against.

## 4. Experiment — when the user says "try X"

One experiment = one idea from the user, one numbered folder, one recorded result. You don't pick
the idea, and you don't turn it into a hyperparameter search — you implement exactly what the
user asked, with default hyperparameters unless they say otherwise.

Almost no experiment starts from zero — except `00`, each one is an **ablation**: it partners with
a base and changes exactly one thing versus it. That isolation is what makes the comparison valid:
reimplement everything from scratch instead of starting from the base, and you no longer know
whether the result moved because of the new idea or because of a setup detail that drifted
(a different feature version, a different random seed, a different filter).

1. **Identify the base** — the experiment this idea builds on. By default it's the **current
   leader**, unless the user explicitly asks to branch off another one (e.g. "try this on top of
   experiment 02, not the leader"). That base is the "Based on" value — it traces the experiment's
   **lineage**.
2. Create `<location>/experiments/NN_<short-name>/` — `NN` is the next sequential number,
   independent of which base it uses (several experiments can share the same base and form
   distinct branches — lineage is a tree, not a chain).
3. **Start from the base's real script** — copy it into the new folder and apply only the change the
   user asked for. Don't rewrite the rest of the pipeline (data loading, features, split) and don't
   "also" fix something nobody asked about — that's a different experiment, not this one. The diff
   between the two scripts is the ablation. Keep the base's checkpoints (see
   [Cross-cutting guardrails](#cross-cutting-guardrails)) intact and add one for the new change.
4. Run it: the primary metric plus the spec's secondaries on the search loop, then once on the
   arbiter. The script writes its metrics to a file in the folder and its console output (with the
   checkpoints) next to it.
5. Write `RESULT.md` inside the folder: hypothesis, base + the concrete diff applied to it,
   metrics, and verdict (see [§7](#7-leaderboardmd--the-standing-record)).
6. Add the row to `LEADERBOARD.md`.

### Completion criterion

`RESULT.md` has all 4 parts (hypothesis, base+diff, metrics, verdict), the script in the folder
reproduces its metrics, and the matching row in `LEADERBOARD.md` carries the same verdict and the
same "Based on" — a `RESULT.md` that doesn't name the base and the exact diff isn't an ablation, and
doesn't close.

## 5. Optimization — when hyperparameter tuning is the right lever

Optuna searches a space efficiently; it doesn't decide whether searching is the right move. Before
opening a study, diagnose first against [reference/diagnostics.md](reference/diagnostics.md): a
large train/val gap on the current leader suggests tuning (regularization) has room to help; a
leader that's already tight on train/val but flat across several model families or feature
ablations (§4) is telling you the ceiling is features or universe, not hyperparameters — say which
one you're seeing before touching Optuna. Tuning a config that can't move because the real
bottleneck is elsewhere burns a budget for nothing.

Once tuning is the right lever, load [reference/optuna.md](reference/optuna.md) for search-space
design, useful hyperparameters per model family, and sampler/pruner choice — don't hand-roll a
grid.

1. **Score against the search loop from §2**, never against the untouched arbiter — the objective
   function returns the CV metric (mean, and report the spread), so the study never peeks at val
   across trials.
2. **Pick short or long — don't default to long.**
   - **Short study** (a few dozen trials, coarse ranges) — the default first move whenever this
     model family hasn't been tuned before. It answers one question: does tuning this family move
     the metric at all.
   - **Long study** (hundreds of trials plus a pruner, ranges narrowed around the short study's
     promising region) — only once the short study showed a real gain AND this family is already
     the confirmed direction across several ablations (§4). Never "let's throw compute at it and
     see" as the first move. Before a long study, warn that it may take a while and ask whether to
     start it.
3. **Record the study as an experiment** — same mechanics as §4: one folder whose script runs the
   study (with its seed and storage under the folder), one `RESULT.md` with the best trial's config
   as the diff versus the base, the CV metric (mean/spread), and the study's param importance (which
   hyperparameters actually mattered). A study that reports only the best number without the
   importance breakdown is a black box nobody can act on later. Evaluate the chosen config once
   against the untouched arbiter, then add the row to `LEADERBOARD.md`.

### Completion criterion

Either (a) tuning was explicitly ruled out, with the diagnosis that pointed elsewhere stated to
the user, or (b) a study ran and closes exactly like §4's experiments — `RESULT.md` with
base+diff+CV metric+param importance, one evaluation against the untouched arbiter, one row in
`LEADERBOARD.md`. Jumping straight to a long study without the diagnosis step, or never asking
the question at all, doesn't close.

## 6. Predictive feature selection — delegated, recorded as an experiment

Selecting features with the target is a search like Optuna's: many looks at a score before landing
on one set. Done outside the search loop it biases every later estimate, so it runs only inside §2's
search scheme and never touches the arbiter. The lab owns the criterion — when to select, what the
result means, whether it enters the lineage; the execution belongs to the support skill
**feature-selection**.

Reach for it when the Data Scientist asks, or when the evidence points there (many features with
~0 importance, heavy redundancy, a constraint on interpretability or latency) — propose it, don't
start it. It needs a closed spec, a search scheme in §2 (not "none yet"; set one up with the user
first) and a current leader.

1. **Assemble the four pieces** that feature-selection receives, all from the lab's state:
   - **matrix revision** — the dataset `result_id`, its `DATASET_CONTRACT.md` (schema, partitions)
     and the training export locations;
   - **search scheme** — the splits of §2, inside the training partition only; arbiter rows never
     enter it;
   - **current leader** — its experiment folder (script and config), its feature set, and its metric
     on the search scheme (mean and spread; if the leader has none yet, compute it with its script
     before invoking);
   - **primary metric** — from the spec, with its direction.
2. **Invoke feature-selection** with the context of this stage (stage `model` puts it in predictive
   mode), the four pieces and `<location>`. The method is chosen there with the Data Scientist; the
   lab doesn't pick it.
3. **Receive** the chosen feature set (a file in `<location>`), its metric on the search scheme next
   to the leader's with the method and its parameters, and the evidence (importances, curves,
   stability) in a notebook-report.
4. **Record it as an experiment of the lineage**, with the mechanics of §4: base = current leader,
   diff = feature set. Create `<location>/experiments/NN_<short-name>/` with the leader's script
   copied and only its feature list replaced by the chosen set; run one evaluation against the
   untouched arbiter. `RESULT.md` holds the hypothesis (method and why), the diff (features dropped
   and kept), the search-scheme metric of the set and of the leader, the arbiter metric, the
   stability summary, and links to the set file and the report. Add the row to `LEADERBOARD.md`.

### Completion criterion

The selection is a numbered experiment whose "Based on" is the leader at the time, whose diff is
exactly the feature set, with one arbiter evaluation and its evidence linked — and no step of the
selection read the arbiter. Adopting the set as the new leader follows the same rule as any other
experiment (§7); the Data Scientist confirms it.

## 7. LEADERBOARD.md — the standing record

The leaderboard is a working artifact of this stage, referenced like any other output: every
experiment gets a row, only one holds the lead at a time. Never drop a row, not even a discarded or
failed one — every attempt stays visible.

```markdown
# Leaderboard — <project>

Matrix revision: <dataset result_id> · Primary metric: <metric, direction>

| # | Folder | Idea | Based on | Primary metric (search / arbiter) | Secondary metrics | Verdict |
|---|---|---|---|---|---|---|
| 00 | `experiments/00_baseline/` | Naive baseline (<rule>) + first simple model (<model>) | — | ... | ... | ✅ comparison floor |
| 01 | `experiments/01_<name>/` | <idea in one sentence> | 00 | ... | ... | ✅ new leader |
| 02 | `experiments/02_<other-name>/` | <another idea, same base — distinct branch, not a chain> | 00 | ... | ... | ❌ discarded |
| 03 | `experiments/03_<selection>/` | Predictive feature selection (<method>) | 01 | ... | ... | ✅ new leader / ⚠ needs review |

## Current leader
Experiment `NN` — <why it wins on the spec's primary metric>.

## Suggested next experiments
- <concrete idea, with a reason — not generic>
```

Verdict is the lab's reading of the result: `✅ new leader` (beats the current leader on the
primary metric) / `✅ valid, no improvement` (expected result, rules out a hypothesis) /
`❌ discarded` (bug, leakage, or invalid setup) / `⚠ needs review` (ambiguous or suspicious result,
see [reference/diagnostics.md](reference/diagnostics.md)). The Data Scientist's decisions on it
(keeping a different leader, discarding an experiment) are recorded by MLLC, not in this file.

Experiments compare only within one matrix revision. A new dataset revision starts a new
leaderboard section whose baseline reruns on it; earlier rows stay as they were.

### Completion criterion

Every experiment has its row, and the "Current leader" block reflects the real winner compared on
the spec's primary metric — not whichever metric flatters the latest idea.

## Guiding the user — simple to complex, no free lunch

Standing reference for §3–§6, not a one-time gate: consult it any time during Baseline,
Experiment, Optimization or Selection, as many times as needed.

No free lunch: no model family is the default right answer. The natural progression after the
baseline is simple→complex with evidence in between, not complexity for prestige: climb a rung
(more features, another model family, regularization, ensembling) only once the current rung has
been tried and the leaderboard shows concretely what it's missing. Load
[reference/experiment-ideas.md](reference/experiment-ideas.md) for the living catalog of next
steps, ordered by increasing complexity, when the user has no concrete idea of what to try.

| Situation | Load |
|---|---|
| Choosing/confirming the primary or secondary metrics | [reference/metrics.md](reference/metrics.md) |
| Choosing the naive baseline or first real model | [reference/baseline.md](reference/baseline.md) |
| Picking a CV/resampling scheme, or checking it for leakage | [reference/validation-strategy.md](reference/validation-strategy.md) |
| Suspicious result (too good, large train/val gap, unstable across folds) | [reference/diagnostics.md](reference/diagnostics.md) |
| Deciding whether/how to run an Optuna study | [reference/optuna.md](reference/optuna.md) |
| Narrowing the feature set against the leader | §6 |
| User has no idea what to try next | [reference/experiment-ideas.md](reference/experiment-ideas.md) |

## 8. Presenting the leader — evidence against the spec

When the current leader meets the spec's "good enough" definition and has passed the
[reference/diagnostics.md](reference/diagnostics.md) checks (not the primary metric alone), present
it to the Data Scientist with its justification against `MODELING_SPEC.md`:

- the primary metric on the arbiter against the "good enough" threshold or margin, and its delta
  over the baseline;
- the secondary metrics and the diagnostics (stability across folds, error by segment, calibration
  when the spec asks for it);
- the constraints of the spec (interpretability, latency, vetoed families) and how the leader meets
  them, with any trade-off stated;
- its lineage: the chain of experiments from the baseline to the leader and what each change
  contributed.

If no experiment reaches "good enough", present that too: the gap, and where the diagnosis places
the ceiling (features, universe, data size). Hand over the spec, the leaderboard, the experiment
folders (scripts, `RESULT.md`) and any report, each with a one-line description, so they are
registered as references of the result. The skill does not declare the stage closed: recording the
result and deciding what follows belong to MLLC and the Data Scientist.

### Completion criterion

The Data Scientist has the leader (or the honest "none yet") with every claim tied to a number from
an experiment folder, measured against `MODELING_SPEC.md`'s "good enough" definition — not just
another experiment with a good metric and no explicit justification.

---

## MODELING_SPEC.md

```markdown
# Modeling Spec — <project/target>

**Matrix revision:** <dataset result_id> — contract: <location of DATASET_CONTRACT.md>

**Business objective:** <one sentence: what decision the model supports>

**Problem type:** <binary classification | multiclass | regression | ranking | time series>
(target and universe: from the universe evidence of the context)

**Primary metric:** <metric, direction> — decides which experiment wins

**Secondary/diagnostic metrics:** <list>

**"Good enough" definition:** <absolute threshold | beat baseline/production model by X>

**Constraints:** interpretability: <yes/no + why>; inference latency: <...>;
dataset size: <...>; vetoed model families: <... or "none">

**Validation/CV scheme:** untouched arbiter: <val snapshot(s) / backtesting folds, from the
universe strategy and the dataset splits>; search loop: <K-fold | stratified K-fold | group K-fold |
time-aware split | none yet>

**Confirmed with user:** <date>
```

---

## Cross-cutting guardrails

- **You guide Optuna, you don't replace it.** Never hand-roll your own grid/random search — but
  don't default to a massive study either: §5 decides whether tuning is the right lever and
  whether the study should be short or long before you touch it.
- **Selection goes through §6.** Never select features with the target outside the search loop,
  and never against the arbiter; a quick "drop the useless ones" on the full training set is a
  selection too.
- **Show the data, not just a number about it.** Every script this skill produces gets read by
  another data scientist, not just executed: after each transformation that changes the data's
  shape or meaning (load, filter/join, feature prep, split, fit, predict), print a checkpoint that
  shows actual rows — `.head()` (or a before/after `.head()` pair when the transformation itself
  is non-obvious), not only a `.shape`/count/metric standing in for it. A count confirms something
  changed; a `.head()` shows what it turned into. Short comments explain intent — they answer
  "why", the checkpoint answers "what did this actually produce" — but neither replaces the other.
- **No imputation by default**: if an experiment needs an algorithm that doesn't handle NaNs
  natively, say so explicitly before imputing.
- **Fail loud**: an experiment that errors or produces a result you can't explain gets recorded as
  `⚠ needs review` or `❌ discarded` — it never gets left out of the leaderboard.
