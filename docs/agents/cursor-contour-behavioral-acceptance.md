# Contour behavioral acceptance in Cursor (issue #116)

This is the behavioral acceptance of MLLC as the contour layer of its skills (spec #100), run
from Cursor under the attestation pattern ADR-0008 set for Cursor parity. It complements the
automated suites (core, the three adapters, the skill catalog lint, the panel), which pin each
piece in isolation but cannot walk an initiative end to end through the Cursor surface.

**Status: contour verified by the agent; live conversational session pending maintainer
attestation.** The agent ran the checks in *What the agent verified* from a Cursor session on
the `feat/100-contorno` branch (PR #117), against a scratch project bootstrapped with the
Cursor adapter. It did not hold a live `/mllc-*` conversation inside that project with real
Athena work, so the checks in *Maintainer attestation* have empty result cells on purpose.

## Environment

| Item | Value |
| --- | --- |
| Date | 2026-10-14 |
| Branch | `feat/100-contorno` at `16d99d5` |
| MLLC version | 0.1.0 (`.cursor/mllc-version`) |
| Python | 3.12.14 |
| Scratch project | `git init` plus `bash adapters/cursor/bootstrap.sh`, no other files |

All suites on the branch were green before the walk: core 207, Cursor adapter 77, Kiro
adapter 103, Copilot adapter 49, panel 423 (5 skipped), skill catalog 149, release 45.

## What the agent verified

### Bootstrap

`bootstrap.sh` provisioned 25 skills into `.cursor/skills/`: the 12 surface skills (router,
seven stage tokens, metacontract, operations, `/mllc-issue`, `/mllc-config`) and the 13
catalog skills. It seeded `.cursor/mllc-bindings.json`, the reference catalog
`.cursor/mllc-golden-rules.md` (three `draft` rules) and the local constitution stub.
`config validate` returned `"valid": true` with `skills_checked: true` over the seven stages.
`jupyter-notebook` was not provisioned.

The catalog now includes `feature-store-explorer`, `s3-persistence-explorer` and
`feature-builder`, which ADR-0008 listed as shipped by no harness. Spec #100 brought every
skill a binding names into the catalog, so this is expected.

### Contour walk

`scripts/acceptance/cursor_contour_walk.py` walks intake through model with the Cursor paths
(`--config-dir .cursor --artifact-root mllc-artifacts`). Each stage composes its context,
writes placeholder artifacts under the assigned `stage_dir`, records the result with its
references, and closes on the Data Scientist's decision. Modeling is closed three ways, the
three closing variants ADR-0008 asks for: with no solution selected, inconclusive, and with a
selected solution. The artifacts stand in for the skills' scientific work: the walk exercises
the contour only. All checks passed on fresh scratch projects:

- At every stage `compose-context` returned the binding from the project's binding file,
  `artifact_location.stage_dir = mllc-artifacts/<stage>`, `orientation.current_stage` equal
  to the stage, and one `artifact_refs` group per earlier stage on the current path.
- `dataset` saw `observe`'s training universe SQL in its context, two stages back, and
  `inspect --stage observe` returned that result complete.
- Every recorded reference kept its description and skill, including those of support skills
  (`feature-builder`, `feature-constructor`, `feature-selection`, `notebook-report`).
- A reference with no description or skill was rejected with `validation_error` and nothing
  was recorded.
- An unreferenced file under `features` was auto-registered with `auto: true`, attributed to
  `athena-feature-engineer`. A file under `features/scratch/` was not registered.
- Each result header kept the effective binding.
- Both no-solution closes (recorded as `descartar` with the cause in the rationale, as the
  `/mllc-model` token prescribes) left no model handoff: `deploy` was not offered and Modeling
  stayed the recommended stage. The selected solution then ended the walk with six results on
  the current path, no recommended stage, and `deploy` offered as the optional next stage.

### Skills

A sweep of every provisioned skill except the two verbatim copies (`athena-lake-explorer`,
`s3-persistence-explorer`) found no mention of `model_dev`, `model-dev-scaffold`,
`attachments/`, `AGENTS.md`, `EDA_SUMMARY`, decision logs, notebooks, globbing, absolute
paths, or a named next skill. Every catalog skill that writes files takes its location from
the context or from the skill that invokes it and sends temporaries to `scratch/`. The
nuclears (`training-universe-builder`, `athena-feature-engineer`, `modeling-dataset-builder`,
`ml-modeling-lab`, `sagemaker-mlops-pipeline`) and `feature-constructor` say explicitly never
to ask where to save. `frame-initiative` writes no files.

Interrogation on material decisions is kept. `training-universe-builder` asks the target one
piece at a time and never infers grain, event, horizon or type without asking. `ml-modeling-lab`
asks the spec one piece at a time. `athena-feature-engineer` reserves the families and the
enabled set for the Data Scientist.

`athena-feature-engineer` closes the stage with `feature-selection` in target-free mode.
`ml-modeling-lab` runs predictive selection through `feature-selection` as an experiment
recorded on its leaderboard. `feature-selection` picks its mode from the context's stage.

### Panel

`mllc-ui` over the walked project returned every reference from `/api/artifacts/<stage>` with
its `description`, `skill` and `auto` flag. The page scripts render the skill and mark
auto-registered files.

### `/mllc-config`

Driven with the commands the `/mllc-config` skill prescribes. The walk script covers the first
two points; the catalog edits were run by hand:

- `config show` returned the seven bindings, the three catalog rules with their statements,
  and the local constitution's path.
- `config set-binding --nuclear no-such-skill` was rejected and left the binding file
  byte-identical. Changing `model`'s support list succeeded, returned the previous binding,
  and the next `compose-context` carried the new one.
- A meaning change to `report-metric-uncertainty` was added as a `(v2)` section, the diff
  was reviewed, and `config validate` passed. The rule statements rode in the `dataset` and
  `model` contexts.
- A section with missing metadata, and one with an unknown force, were rejected with an
  error naming the rule.

## Deviations

Each one has its own ticket:

| Observed | Ticket | Status |
| --- | --- | --- |
| After a `(v2)` is added, the context carries both versions of the rule as effective, with two different statements. | #118 | Fixed (`16010f6`, `3888d3e`) |
| `config validate` reports only the first invalid catalog section; the second shows up after fixing the first. | #119 | Fixed (`0b7b55c`, `78783c4`) |
| The panel lists files under `scratch/` as unreferenced outputs, next to the stage's real outputs. | #120 | Fixed (`1ad611a`) |
| The metacontract says alignment is never written into a skill; the adopted skills now carry it. | #121 | Fixed (`5cab05b`) |

None of them broke the walk.

### Re-verification after the fixes

On 2026-10-15, on `feat/100-contorno` at `5468245`, the agent bootstrapped a fresh scratch
project with the Cursor adapter and reran `cursor_contour_walk.py`: all checks passed. In the
walked project:

- With a `report-metric-uncertainty (v2)` section added, the `model` context carried only
  v2 and its statement.
- With two malformed sections added (missing metadata, unknown force), `config validate`
  returned `validation_error` with one `catalog` problem for each, naming both rules.
- The panel's `features` listing showed the four referenced outputs and left out
  `scratch/tmp_probe.sql` and a file under `.ipynb_checkpoints/`.
- The metacontract wording is pinned in all three harnesses by the skill catalog lint.

The suites were green on that commit: core 226, Cursor adapter 79, Copilot adapter 51,
Kiro adapter 105, panel 428 (2 skipped), `tests` plus release 194 (4 skipped).

## Maintainer attestation

These checks need a person driving a live Cursor chat in a project bootstrapped with the
Cursor adapter, with Athena access, walking one real initiative from `/mllc-intake` to the
Modeling close. For each, record `Pass`, `Fail` or `Blocked`, the date and what you observed.
Every `Fail` gets its own ticket.

| # | Check | Result | Date | Observed | Ticket |
| --- | --- | --- | --- | --- | --- |
| 1 | At each stage the agent runs `compose-context` with `--config-dir .cursor --artifact-root mllc-artifacts` and loads the nuclear skill named in `binding`, without opening `.cursor/mllc-bindings.json` or anything under `.mllc/`. | | | | |
| 2 | No skill globs or lists the filesystem for earlier stages' work; it reads `artifact_refs` or asks for `inspect --stage` / `--result-id`. | | | | |
| 3 | No skill asks where to save anything; outputs land under `mllc-artifacts/<stage>/`. | | | | |
| 4 | The skills still ask material decisions one piece at a time (target, horizon, sampling, metric, what counts as enough). | | | | |
| 5 | The features stage closes after a target-free basic filter run by `feature-selection`. | | | | |
| 6 | Modeling records predictive feature selection as an experiment on the leaderboard. | | | | |
| 7 | Each recorded result shows its outputs with description and skill in the panel. | | | | |
| 8 | `/mllc-config` shows the configuration, changes a binding, and edits a golden rule only after showing the diff and getting an explicit yes. | | | | |
| 9 | `/mllc-model` offers the three closes (select a solution, close with no solution selected, close inconclusive) and records the one you choose with its cause. Say which one you used. | | | | |

Attested by: ______________________ Date: __________

## Reproducing the contour walk

From an empty directory:

```bash
git init
bash /path/to/pr-ai-mllc/adapters/cursor/bootstrap.sh
python3 /path/to/pr-ai-mllc/scripts/acceptance/cursor_contour_walk.py
```

It exits non-zero when any check fails.
