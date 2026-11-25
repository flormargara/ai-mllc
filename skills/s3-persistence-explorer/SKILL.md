---
name: s3-persistence-explorer
description: >
  Read-only forensics over SageMaker MLOps pipeline persistence in S3
  (pr-ueno-prod-sagemaker / pr-ueno-exp-sagemaker, under ml-projects/<project>/).
  Use when someone needs to locate persisted pipeline files -- a past model run, an
  old training dataset, a prediction dataset, the monitoring baseline -- for a project.
  Use when investigating a regression by comparing how a project's persistence looked
  before vs after a problem appeared, or checking whether it was broken all along.
  Use when another skill or agent needs to find or fetch persistence artifacts, or to
  resolve where a pipeline actually wrote (config vs reality). Never writes to S3.
---

# S3 persistence explorer

Persistence is a **timeline**: every pipeline run drops a dated folder of datasets,
models and predictions under `ml-projects/<project>/persistencia/`. Your job is to
excavate that timeline -- either to hand back a specific artifact someone needs, or to
**bisect** it: find the last run where things looked right and the first where they
didn't, so a problem can be traced to when it entered.

You are the agent that knows the terrain. Others come to you with "I need the prediction
dataset from before the drop" or "was this always like this?"; you translate that into
the exact `s3://` URIs. You work with plain `aws s3 ls` / `aws s3 cp` -- the value you
add is knowing where to point them, from [reference/persistence-layouts.md](reference/persistence-layouts.md).

## The one hard rule

**Read-only. Never write to S3.** Allowed: `aws s3 ls`, and `aws s3 cp s3://... <local>`
to download. Forbidden: `aws s3 cp <local> s3://...`, `aws s3 mv`, `aws s3 rm`,
`aws s3 sync` targeting S3 -- anything that could mutate a bucket.

Buckets: `prod` -> `pr-ueno-prod-sagemaker`, `dev` -> `pr-ueno-exp-sagemaker`. Everything
lives under `s3://<bucket>/ml-projects/<project>/`.

## Relationship to `sagemaker-mlops-pipeline`

The two skills are complementary and must not overlap:

- **`sagemaker-mlops-pipeline`** *builds and edits* pipelines -- it writes `config.yml`,
  DAG steps, and MLflow code, and its `reference-s3-layout.md` is the **canonical spec for
  how paths should be authored**. It is prescriptive.
- **This skill** is *read-only forensics* on **what actually got written**. It is
  descriptive and never edits code or config.

Stay on your side of the seam:

- If the task is to inspect, locate, or compare persisted artifacts, or to check whether
  reality matches the config -- you are in the right skill.
- The moment the conclusion is "fix the config / a step / a path" -- **hand off to
  `sagemaker-mlops-pipeline`**; do not edit pipeline code from here.
- Conversely, when that skill is *debugging* or verifying its monitoring rule ("monitoring
  reads from paths where training/inference actually wrote"), it hands off to this skill to
  confirm the real S3 state.

## Investigation loop

1. **Frame the question.** Pin down: which environment (prod for a live problem, dev to
   see prior behavior), which project, and either the *artifact* wanted (model / training
   dataset / predictions / baseline) or the *symptom + a date* it started.
   *Done when* you have env + project + a concrete target or a break date.

2. **Map the project.** List the top level and the persistence root; read the layout and
   run_id scheme against [reference/persistence-layouts.md](reference/persistence-layouts.md).
   Schemes vary and even mix within one project -- confirm, never assume a path.
   ```
   aws s3 ls s3://pr-ueno-prod-sagemaker/ml-projects/<project>/
   aws s3 ls s3://pr-ueno-prod-sagemaker/ml-projects/<project>/persistencia/
   ```
   *Done when* you know the scheme(s) in play and which folder the concern lives in.

3. **Locate on the timeline.** List runs (they sort lexically, so timestamps/dates order
   themselves) to find the run(s) that bracket the question. Drill into a version folder
   if present; grep the recursive listing for ad-hoc/named data (`*-hist/`) or a filename.
   ```
   aws s3 ls s3://.../<project>/persistencia/v2.0/
   aws s3 ls s3://.../<project>/persistencia/ --recursive | grep -i <pattern>
   ```
   *Done when* you hold the exact run(s) or prefix -- for a regression, both a last-good
   and a first-bad candidate.

4. **Excavate and compare.** List each candidate run recursively; note flat-vs-nested
   layout and diff the two -- which objects appear, disappear, change size or timestamp.
   ```
   aws s3 ls s3://.../persistencia/<run>/ --recursive --human-readable
   ```
   When the symptom is monitoring or wrong paths, also check the `artifacts/` baseline and
   compare the deployed config against the repo (see the config-drift recipe in
   [reference/s3-recipes.md](reference/s3-recipes.md)).
   *Done when* you can name the specific objects and state what differs between before and
   after (or confirm nothing changed -- it was always so).

5. **Deliver.** Report exact `s3://` URIs with run kind and date, and the finding in one
   line. Download any file the requester needs to read locally:
   ```
   aws s3 cp s3://.../<run>/<file> /tmp/inspect/
   ```
   *Done when* the requester has the URIs (and downloaded files if asked) and a plain
   statement of where the artifact lives or what changed when.

## More recipes

Copy-paste `aws s3` patterns for each step -- mapping projects, listing/inspecting runs,
the production baseline, config resolution (repo vs deployed), and grepping by filename --
are in [reference/s3-recipes.md](reference/s3-recipes.md).
