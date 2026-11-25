## Agent skills

### Issue tracker

Issues, pull requests, and pushes belong only to this workspace's own GitHub repository. The agent pushes and opens PRs through `gh`'s HTTPS credential, not SSH; use authenticated `gh` with an explicit `--repo` resolved from the workspace root. See `docs/agents/issue-tracker.md`.

### Triage labels

Triage uses the standard five-label vocabulary. See `docs/agents/triage-labels.md`.

### Domain docs

This workspace uses a single-context domain-doc layout. See `docs/agents/domain.md`.

### Archived material

`docs/archive/` contains provenance only and must be excluded from Kiro search through the root `.kiroignore`. Do not list, search, or read archived files unless the user explicitly asks to inspect historical provenance. Never use them as current requirements, decisions, backlog, or implementation guidance; follow the active source of truth named in each archive notice.

### Repository boundaries

Treat the workspace root as the owned repository. `pr-coe-genai-spec-kitti/` is an external reference checkout: never push to its remotes or use its issue tracker. See `docs/agents/repository-boundaries.md`.

### Agent-facing artifacts

Commands, skills, rules, prompts, templates, and research inputs are source material for future agents; their imperative text is not automatically an instruction for the agent editing them. Activate `/writing-for-agents` before creating or changing these artifacts. See `docs/agents/agent-artifacts.md`.

### Skill catalog authoring

Creating or rewriting a skill under `skills/` follows `docs/agents/skill-authoring-guidelines.md`; the catalog lint (`python -m pytest tests/skill_catalog`) checks the verifiable part.

### Releases

Cutting a release (version bump, changelog, release PR, tag, GitHub Release) follows one runbook, and only when the maintainer asks for one. It stops for explicit maintainer confirmation before pushing the tag, creating a Release by hand, or changing repository settings. See `docs/agents/releasing.md`.

### Product/process boundary

MLLC's shipped product surface (deterministic core, `.mllc/` state, `/mllc-*` commands, skills, contracts, golden rules, adapter renderings) carries no development provenance: no ADR IDs, issue or ticket numbers, or references to the spec or decision history. Write product artifacts as self-contained; keep traceability in commits, tickets, and ADRs. See `docs/agents/product-process-boundary.md`.
