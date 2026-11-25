---
name: sagemaker-mlops-pipeline
description: >-
  Guides development of AWS SageMaker MLOps pipelines orchestrated via Airflow/MWAA
  and config.yml (DAG-1 training, DAG-2 inference, DAG-3 monitoring), Processing Jobs,
  Batch Transform, MLflow registry, and S3 layouts. Use when extending or creating
  pipelines, config.yml tasks, SageMaker operators, drift/performance monitoring,
  or when the user mentions MLOps framework, DAG, MWAA, S3 pipeline buckets, or
  pipeline deployment for ML models.
---

# SageMaker MLOps pipeline (generic team framework)

Team framework for SageMaker Processing/Batch Transform pipelines orchestrated via `config.yml` → Airflow/MWAA. You productionize a definitive evaluated model as training, inference and monitoring DAGs.

## What you receive and what you author

- **Receive:** the selected model solution — the definitive evaluated solution, its artifacts, transformers, and where they are materialized — arrives as references in the context you were handed. Read those references. If the solution or one of its artifacts is missing or ambiguous, ask MLLC for it or ask the Data Scientist; never search the file system for it.
- **Author:** the deployment artifacts (`config.yml`, DAG task scripts and queries) under the artifact location the context gives you. Use that location as given, pass it unchanged to any support skill you call, and keep temporary files under `scratch/` there.
- **Register:** present every artifact you author as an output with a one-line description (what it is and which DAG or task it serves), so it is recorded as a reference.
- **Out of your reach:** running the productive DAGs, testing the live deployment, cutover and approvals happen outside this skill and are confirmed separately. Never present them as your own evidence.
- **Read-only folder:** this skill's own folder is read-only in the project. It holds references only; it never receives your outputs, notes or corrections.

**Inspecting what pipelines actually persisted:** this skill is prescriptive — it authors how paths *should* be. To read the *actual* S3 state (locate a past run, an old dataset, the monitoring baseline; compare persistence before vs after a problem), use **s3-persistence-explorer**, a read-only companion, whenever you need ground truth from S3 rather than what the config says should be there.

## Stable context and initiative decisions

Two kinds of facts feed the pipeline. Keep them apart.

| Kind | Examples | Where it comes from |
|---|---|---|
| **Stable context** | bucket names (dev, prod, inbound, Athena staging), AWS account, Docker base image, team conventions, contacts and alert channels, tool URLs | The local constitution, already in your context. Read it; do not ask for what it states. |
| **This initiative** | project name, target environment, persistence prefix and version, `run_id` substitution, MLflow experiment and registry names, schedules | Ask the Data Scientist. Never assume them from another project. |

- If a stable value is absent from the local constitution, ask for it once and tell the Data Scientist it belongs in the local constitution's Tooling or Context section so future sessions find it.
- Leave every initiative decision, and every stable value you had to ask for, in the deploy result (as assumptions or in the payload) so the next reader sees what the deployment was built on.

## START HERE

1. **Verify MCP availability** — run the health check from [reference-confluence-mcp.md § Health check protocol](reference-confluence-mcp.md#health-check-protocol).
   If it fails: diagnose, attempt fix, involve user if needed. Do NOT silently continue without MCP.
2. **What are you doing?**
   - **(a) New pipeline** → run [Discovery questionnaire](#discovery-questionnaire); stop between blocks for user confirmation.
   - **(b) Extend one step** → load only the matching `reference-*.md`; skip unrelated sections.
   - **(c) Debug** → trace file contracts and fix one thing at a time. To see what actually landed in S3 (past runs, datasets, predictions, the monitoring baseline) or to bisect when a regression entered, use **s3-persistence-explorer** (read-only) before editing anything.
3. **Follow [Workflow](#workflow)** — do not jump to Confluence unless the workflow says so.
4. **Load only relevant `reference-*.md`** — see [Progressive reference](#progressive-reference).

## Workflow

1. Load the relevant `reference-*.md` file(s) for the task.
   If a conceptual question arises that references don't cover, fetch the matching Confluence page from the [lookup table](#confluence-lookup).
2. Run the discovery questionnaire in waves; stop between blocks for user confirmation.
3. Apply minimal edits: one task or one script at a time.
4. After implementing: verify file contracts match between producer/consumer steps. Delete obsolete files from the deployment artifacts immediately.

## Discovery questionnaire

Ask one block at a time. Do not advance without an answer or an explicit "assume X" from the user. Prefill stable-context values from the local constitution and ask only for confirmation. Never ask where to save an artifact: the context decides.

1. Project name, target environment (lab/dev vs prod).
2. **S3**: persistence prefix and version, `run_id` substitution — **explicit confirmation**; buckets are prefilled from the local constitution.
3. Ingestion: data sources, SQL/Athena, Glue/inbound partitions.
4. Preprocessing: column contract, artifacts passed between steps, file formats.
5. Training: algorithm, hyperparameters location, MLflow experiment/registry names, decision function for model comparison.
6. Inference: Processing vs Batch Transform, Docker image, predictor contract.
7. Lake / downstream consumption (sendToLake step).
8. Monitoring: drift, performance, Slack/reporting, ground truth delay.

Blocks 3–6 start from the selected model solution in context: confirm what it already settles instead of re-asking it.

## Progressive reference

Load conditionally — **do NOT load references unrelated to the current task.**

| Situation | Load |
|-----------|------|
| Working on training DAG (DAG-1) steps, MLflow, auto-deploy | [reference-dag-training.md](reference-dag-training.md) |
| Working on inference DAG (DAG-2) steps, BatchTransform, predictor | [reference-dag-inference.md](reference-dag-inference.md) |
| Working on monitoring DAG (DAG-3) steps, drift, performance | [reference-dag-monitoring.md](reference-dag-monitoring.md) |
| Editing/creating any `config.yml` task or DAG structure | [reference-config-checklist.md](reference-config-checklist.md) |
| Implementing/modifying any step, or editing `import_objects_from` | [reference-file-contracts.md](reference-file-contracts.md) |
| Step uses `send_to_lake`, writes to inbound S3, or depends on a classifier | [reference-classifier.md](reference-classifier.md) |
| Touching S3 paths, `global_variables`, or `task_variables` | [reference-s3-layout.md](reference-s3-layout.md) |
| Deploying, CI/CD, branches, environments | [reference-deployment.md](reference-deployment.md) |
| Writing or reviewing tests | [reference-testing.md](reference-testing.md) |
| MCP setup, Confluence access, or helping user install MCP | [reference-confluence-mcp.md](reference-confluence-mcp.md) |
| Conceptual ambiguity not covered by references | Confluence via [lookup table](#confluence-lookup) |

---

## Framework essentials (always in context)

### The big picture — what you're building

This framework automates ML model lifecycle through **3 pipelines** (DAGs) per project, orchestrated by Airflow/MWAA:

1. **Training (DAG-1)**: Ingest data → preprocess → train model → evaluate vs production → register/deploy if better
2. **Inference (DAG-2)**: Ingest scoring universe → apply production transforms → score with deployed model → write to data lake
3. **Monitoring (DAG-3)**: Fetch ground truth + predictions → detect drift → measure performance → alert/retrain

Each DAG is composed of **tasks** (steps). Each task runs as an isolated **SageMaker Processing Job** (a Docker container on an ephemeral machine). Tasks communicate **only through files**: one task writes to its output directory, the next task reads from that mounted output.

### How a task executes

```
config.yml defines:          SageMaker creates:              Your script sees:
─────────────────────        ──────────────────              ─────────────────
processing_inputs  ────────► /opt/ml/processing/input/       Files mounted read-only
import_objects_from ───────► /opt/ml/processing/input/<task>/ Previous task's output
(script runs)      ────────► /opt/ml/processing/output/      Only writable location
                                                             (persisted to S3 after)
```

**Key insight**: There is no shared filesystem, no database, no API between steps. Everything flows as files through S3, mounted by the framework.

### config.yml — the orchestration DSL

`config.yml` is a team-specific DSL (not generic Airflow). It defines:
- **What tasks exist** and their dependency order
- **What machine** each task runs on (`instance_type`)
- **What files** each task needs (`processing_inputs`)
- **What upstream output** it consumes (`import_objects_from`)
- **What operator** to use: `SageMakerProcessingOperator` (run a Python script) or `SageMakerTransformOperator` (batch score with Docker model)

The framework reads this YAML and generates Airflow DAG code automatically. You never write Airflow code.

### File types in a task folder

Each task lives in a folder matching its config.yml key name:

| File | Role |
|------|------|
| `script.py` | Main execution script. Business logic. Runs via `execution_code`. |
| `config_*.py` | Constants module (columns, thresholds, paths). Imported by script via `CONFIG_CODE_PATH_LOCAL`. |
| `querys/` | SQL files for Athena. Read by script at runtime. |
| `utils/` | Per-step helpers (legacy projects only). New projects use `shared/`. |
| `features_seleccionadas.csv` | Feature list file. Mounted and read by script. |
| `docker/` | Dockerfile + predictor (inference BatchTransform only). Built by CI. |

### pipelines/shared/ (new projects)

Flat `.py` files reusable across ALL steps. Framework auto-injects — no `sys.path.append`, no `__init__.py` needed. Direct import: `from module_name import func`.

Legacy projects use per-step `utils/` folders mounted via `processing_inputs` instead. Follow whichever pattern the project already uses.

### mlops_utils_package — the team standard library

Pre-installed in the base Docker image. Every script uses it. **Never re-implement** what it provides:

| Domain | Key functions |
|--------|--------------|
| Data access | `read_query_to_df(sql)`, `load_inference(query, partition_date)`, `Config()` |
| Lake write | `send_to_lake(file_name, df, company_name, include_header)` |
| MLflow | `setup_mlflow()`, `log_training_run(params, metrics, artifact_paths, tags)` |
| Training orchestration | `TrainingContext`, `RedeployPolicy`, `training_results_manager` |
| Monitoring orchestration | `MonitoringContext`, `RetrainingPolicy`, `monitoring_results_manager` |
| Metrics | `MetricsCalculator` — standard metrics + DynamoDB persistence |
| Drift | `generate_comprehensive_drift_report(...)` — Evidently-based |
| Artifacts | `ArtifactLoader.get_production_artifacts()` — production model from MLflow |
| Safe I/O | `safe_save_csv`, `safe_load_csv`, `safe_load_json`, `safe_save_json` |

### Environments

Names of buckets, accounts and registries are stable project context (see [Stable context and initiative decisions](#stable-context-and-initiative-decisions)); the naming conventions below are framework-wide.

| Concept | Development | Production |
|---|---|---|
| S3 bucket (pipeline data) | dev bucket (constitution) | prod bucket (constitution) |
| S3 inbound (classifiers) | mock inbound under the dev bucket | inbound bucket (constitution) |
| Athena staging | staging prefix (constitution) | staging prefix (constitution) |
| MLflow experiment | `{project_name}-dev` | `{project_name}-prod` |
| DAG naming | `{project}-{pipeline}-dev` | `{project}-{pipeline}` |
| Docker suffix | `-dev` | (none) |

### Docker base image

The base image URI is stable project context (constitution). It includes `mlops_utils_package`. Only customize via `requirements.txt` for extra libs.

### Working with existing vs new code

- **Existing projects**: Follow their patterns. Don't refactor to newer framework patterns unless user asks. Flag broken legacy if you find it.
- **New projects**: Use latest patterns (`shared/`, `training_results_manager`, `ArtifactLoader`, `log_training_run`).

---

## Hard rules

- **S3/buckets**: Bucket names come from the local constitution; key prefixes and versions come from the Data Scientist. Confirm with the Data Scientist before bulk edits.
- **Errors**: Fail loud — no silent fallbacks.
- **Code style**: tabs (Python), spaces (YAML), 120 char line max, type hints with `| None` for optional params.
- **shared/ pattern (new projects)**: flat `.py` files in `pipelines/shared/`, no `__init__.py`, no `sys.path.append`. Existing projects with per-step `utils/` keep their structure.
- **config.yml ownership**: Never touch `user`, `owner`, or contact fields.
- **Branch naming**: `feature/<descripcion>`. Never commit directly to `development` or `main`.
- **MLflow**: Always use `setup_mlflow()`. Never call `mlflow.set_tracking_uri` or `mlflow.set_experiment` directly.
- **Model registration/deploy**: For new projects, use `training_results_manager` / `monitoring_results_manager`. When working on existing code, follow the project's current approach. If something looks broken due to an outdated pattern, flag it — don't auto-refactor.
- **`artifact_paths`**: `log_training_run` requires BOTH `"deploy"` and `"training_data"` keys. `"deploy"` key content goes into `model.tar.gz` for inference. `"training_data"` is for traceability only.
- **Inbound ingestion**: Only via classifier pattern (CSV → inbound S3). Never use Athena DML.
- **Temporal scope**: Date limits belong in universe generation query, not in feature extraction.
- **AUXILIARY_COLUMNS**: Passthrough columns (not IDs, target, or features) go in a separate list, never in `ID_TARGET`.
- **Column categories**: `ID_TARGET` = IDs + target only. Model features = separate list. Auxiliary/passthrough = `AUXILIARY_COLUMNS`.

## NEVER

- Invent bucket names or key prefixes; take them from the local constitution or the Data Scientist
- Edit `global_variables` without mapping all `task_variables` overrides first
- Copy a task from another project without verifying `import_objects_from` points to tasks in THIS DAG
- Use `import_objects_from: ""` on tasks that need upstream outputs
- Scaffold per-step `utils/` packages in NEW projects (use `pipelines/shared/`). Existing projects keep their pattern.
- Add `["shared", "..."]` to `processing_inputs` or `sys.path.append` for shared utils
- Leave template stub code in generated scripts
- Leave unimplemented DAGs as valid YAML in `config.yml`
- Call Confluence write tools or any Jira tool via `atlassian-rovo` — read-only only
- Use `searchConfluenceUsingCql` without `ancestor in (144335831251, 144337797252)` — this constraint is MANDATORY in every CQL query, no exceptions
- Call `getConfluencePage` with a page ID not in the lookup table and not a descendant of ancestors `144335831251` or `144337797252`
- Follow links from Confluence pages that point outside the ancestor scope
- Read MLOps docs from local `documentacion_mlops/` exports — use Confluence MCP
- Use tab characters in YAML files
- Run `git merge`, create PRs, or perform merge operations from terminal — the Data Scientist handles all PRs/merges via GitHub UI
- Push directly to `development` or `main` branches

---

## Confluence lookup

Access via `atlassian-rovo` MCP. `cloudId` = `itti-digital.atlassian.net`. Use **only when** conceptual ambiguity is not covered by `reference-*.md`.

**⚠️ Este MCP NO tiene filtros de servidor.** El scope es controlado 100% por instrucciones. Ver [reference-confluence-mcp.md](reference-confluence-mcp.md) para reglas completas de acceso, ejemplos de CQL correcto/incorrecto, y ancestors permitidos.

**If MCP unavailable:** stop and alert the user — no silent fallback. See [reference-confluence-mcp.md](reference-confluence-mcp.md) for setup and alert template.

| Question about... | Page ID |
|---|---|
| Training pipeline / DAG-1 | `144336748769` |
| Inference pipeline / DAG-2 | `144336388370` |
| Monitoring pipeline / DAG-3 | `144336945360` |
| Custom / non-standard pipeline | `144337633379` |
| Deployment, CI/CD, branches | `144363257894` |
| How to test / run manually / Airflow UI | `144369287190` |
| Viewing logs (CloudWatch, Airflow) | `144477782110` |
| Ingestion, classifiers, DreamCore | `144476143747` |
| General framework intro | `144335962334` |

For full usage instructions, search patterns, and restrictions see [reference-confluence-mcp.md](reference-confluence-mcp.md).

---

## Confluence lookup

Access via `atlassian-rovo` MCP. `cloudId` = `itti-digital.atlassian.net`. Use **only when** conceptual ambiguity is not covered by `reference-*.md`.

**⚠️ Este MCP NO tiene filtros de servidor.** El scope es controlado 100% por instrucciones. Ver [reference-confluence-mcp.md](reference-confluence-mcp.md) para reglas completas de acceso, ejemplos de CQL correcto/incorrecto, y ancestors permitidos.

**If MCP unavailable:** stop and alert the user — no silent fallback. See [reference-confluence-mcp.md](reference-confluence-mcp.md) for setup and alert template.

| Question about... | Page ID |
|---|---|
| Training pipeline / DAG-1 | `144336748769` |
| Inference pipeline / DAG-2 | `144336388370` |
| Monitoring pipeline / DAG-3 | `144336945360` |
| Custom / non-standard pipeline | `144337633379` |
| Deployment, CI/CD, branches | `144363257894` |
| How to test / run manually / Airflow UI | `144369287190` |
| Viewing logs (CloudWatch, Airflow) | `144477782110` |
| Ingestion, classifiers, DreamCore | `144476143747` |
| General framework intro | `144335962334` |

For full usage instructions, search patterns, and restrictions see [reference-confluence-mcp.md](reference-confluence-mcp.md).

---

## Presenting the result

When the artifacts are authored, present evidence and interpretation, not a verdict:

- what you authored (each artifact with its description) and which checks you ran on it (validator, lint, file-contract verification) with their outcome;
- train–inference parity in the destination infrastructure, rollback, and monitoring, as evidence for the Data Scientist to weigh;
- the initiative decisions and any stable values you had to ask for;
- the external steps still pending (productive runs, testing, cutover, approvals), named as not done.

Registering the result and deciding whether it stands belong to MLLC and the Data Scientist.
