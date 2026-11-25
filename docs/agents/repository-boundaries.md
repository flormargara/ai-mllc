# Repository boundaries

## Owned repository

`/home/sagemaker-user/pr-ai-mllc` is the workspace's owned Git repository. Run Git operations against this root explicitly, especially when the current directory may be inside another checkout.

Once its `origin` is configured, this repository is the only destination for workspace branches, pushes, pull requests, and issues.

## External reference checkout

`/home/sagemaker-user/pr-ai-mllc/pr-coe-genai-spec-kitti` is an external checkout owned by `itti-data`. It is reference material, not the workspace's upstream.

Allowed local uses include reading it, searching it, running non-destructive checks, and making local experimental edits when the task explicitly requires them. Local commits or branches must remain local unless the user explicitly replaces this policy after obtaining authorization from the owner.

Hard guardrails:

- Never push any ref to a remote of this checkout.
- Never create pull requests, issues, releases, or tags in `itti-data/pr-coe-genai-spec-kitti` for workspace work.
- Never change its remote to point at the workspace repository.
- Never infer the issue tracker or push target from the current working directory.

The checkout is ignored by the root repository so it cannot be accidentally staged as an embedded repository. Its local `origin` push URL is intentionally disabled; the fetch URL remains available for reading upstream changes.

## Safe targeting

Use an explicit repository root for mutating Git commands. Check `git rev-parse --show-toplevel` and `git remote -v` before the first push in a session. A successful Git command is not evidence that the selected repository is owned.
