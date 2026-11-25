# Reference: deployment and CI/CD

Load when deploying pipelines, troubleshooting CI failures, or understanding branch/environment flow.

## Branch flow (mandatory)

```
feature/<descripcion> → development → staging → main
```

- `feature/*` → `development`: deploys to dev environment
- `development` → `staging`: **mandatory** step (no CI runs, but required for consistency)
- `staging` → `main`: deploys to production

**Never** commit directly to `development` or `main`.

## Environments

Both dev and prod live in the same AWS account and the same Airflow instance (account and bucket names: local constitution).

| Aspect | Development | Production |
|--------|-------------|------------|
| DAG name | `{project}-{pipeline}-dev` | `{project}-{pipeline}` |
| Schedule | Disabled (manual trigger only) | Active per `schedule_interval` |
| Step selection | Can run individual steps | Full pipeline only |
| S3 bucket | `<dev-bucket>` | `<prod-bucket>` |
| S3 path | `ml-projects/{project}/...` | `ml-projects/{project}/...` |
| Docker images | Suffix/tag `-dev` in ECR | No suffix |
| SageMaker models | Suffix `-dev` | `{project}-mM` |
| Slack notifications | DMs only | Channels + DMs |
| Classifier behavior | Writes to mock S3, no real ingestion | Real classifier fires |

## CI/CD pipeline (GitHub Actions)

Triggered on PR creation. Steps:

1. **Detect pipelines changes** — skips if no pipeline files changed
2. **Enforce branch flow** — validates consecutive branch path
3. **Run validator** — validates `config.yml` structure and repo layout
4. **Run pylint** — syntax errors (parallel with validator)
5. **Build and push docker image** — only if Dockerfile/step files changed
6. **Deploy model** — creates SageMaker Model if mlflow_models or docker changed
7. **Upload dag** — uploads DAG definitions to Airflow
8. **Update metadata** — internal project metadata in DynamoDB

## Key rules

- **Do NOT merge before CI completes** — CI compares branches; early merge causes failures
- **Do NOT run git merge, PR creation, or merge operations from the terminal** — user handles all PRs and merges manually through GitHub UI. Agent role is limited to: committing code, pushing to feature branches, and advising on deployment steps.
- PR to dev dispatches dev deployment; PR staging→main dispatches prod deployment
- All pipelines in repo deploy together (even unchanged ones get their DAGs uploaded)
- Unimplemented DAGs must be **fully commented out** in config.yml — incomplete DAG breaks deployment

## Silencing unused pipelines

If template code exists but pipeline isn't ready, comment entire `DAG-n` block:
```yaml
# DAG-3:
#   default_args:
#     pipeline: "monitoring"
#     ...
```

## Testing in development

### Manual trigger
Airflow UI → DAG → Play button (▶)

### Selective step execution (dev only)
Airflow UI → "Trigger DAG w/ config" → select specific steps to run. Useful when debugging step 4 without re-running steps 1-3.

## Viewing logs

Pipeline logs in CloudWatch. Access via Airflow UI → task instance → Log.

## Deployment failure

- Red status in Actions tab
- Slack alert sent to PR author
- Check Actions → specific job → logs for error detail
- Fix issue on feature branch, push again (CI re-runs on same PR)

## Auto-deploy (from training report)

When `training_results_manager` with `auto_redeploy=True` detects `model_is_better`:
1. Creates branch: `mlops/auto-model-update-{model_name}-v{version}-{YYYYMMDD-HHMMSS}`
2. Opens PR against `main`
3. If CI passes → auto-merge
4. Only one auto-deploy PR open at a time (checks for existing)
