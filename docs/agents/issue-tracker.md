# Issue tracker

Work for this workspace belongs in GitHub Issues of the repository rooted at `/home/sagemaker-user/pr-ai-mllc`.

## Repository identity

The root repository's `origin` is the only authority for the tracker identity. Before reading or mutating issues, resolve that remote from the workspace root and verify the exact GitHub `owner/repository`.

If the root has no GitHub `origin`, the tracker is not configured. Ask the user for the owned repository URL instead of inferring a repository from the current directory or falling back to another checkout.

`pr-coe-genai-spec-kitti/` and `itti-data/pr-coe-genai-spec-kitti` are never valid trackers for workspace work.

## Tools

Use direct `git` commands for local work in the owned root repository — branches, commits, and fetches. Git does not manage GitHub Issues or other GitHub-hosted resources.

The agent's only GitHub credential is `gh`'s token over HTTPS. `origin` is typically an SSH remote the agent has no key for, so an SSH push fails. Push through `gh`'s credential over HTTPS in one shot, without changing git config or putting the token in a URL:

```
git -c credential.helper='!f(){ echo username=x-access-token; echo "password=$(gh auth token)"; };f' \
  push https://github.com/<owner>/<repository>.git <branch>
```

Reach for this the first time a push is needed. Skip the plain SSH push against `origin`: it will fail, so trying it first only wastes a turn.

Use the authenticated GitHub CLI (`gh`) for Issues, pull requests, labels, comments, and other GitHub operations. Always pass an explicit `--repo <owner/repository>` derived from the root repository's `origin`; do not let `gh` infer a repository from the current directory because the workspace contains an external checkout.

Before the first GitHub operation in a session:

1. Run `gh auth status` and require an active authenticated account.
2. Resolve the root `origin` to its exact `owner/repository`.
3. Verify that same repository with `gh repo view <owner/repository> --json nameWithOwner,viewerPermission`.

If `gh` is unavailable, unauthenticated, or cannot access the owned repository, prepare the requested title, body, labels, or command for the user instead of publishing to another repository.

## Mutating issues

Before creating, editing, labeling, closing, or commenting on an issue:

1. Confirm the root repository has the intended GitHub `origin`.
2. Confirm `gh repo view` resolves the same `owner/repository` and grants the required permission.
3. Pass `--repo <owner/repository>` to every `gh issue` or `gh label` mutation.
4. Apply labels from `docs/agents/triage-labels.md` when triage is involved.

## Pull requests

When the user asks for a pull request, go straight to `gh`: push the branch over HTTPS with `gh`'s credential (see Tools), then `gh pr create --repo <owner/repository> --base <base> --head <branch>`. Always pass `--repo` explicitly. Pull requests are not part of the automated triage request surface by default. Never create or mutate pull requests in the external reference checkout.
