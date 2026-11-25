# Product surface vs. development artifacts

MLLC is a product built out of agent-facing artifacts: commands, skills, stage
contracts, golden rules, and the `.mllc/` state layout. That makes two
look-alike layers easy to confuse, and confusing them contaminates the product
with its own construction history. Keep the line sharp.

## The two layers

- **Product surface** — everything MLLC materializes into a target project when
  installed or activated: the deterministic core, the `.mllc/` state layout and
  its templates, the `/mllc-*` command / skill / contract / golden-rule
  artifacts, and each per-harness adapter rendering. The Data Scientist's agent
  reads these at runtime, in a project that has never seen this repository.
- **Development artifacts** — everything that exists to *build* MLLC in this
  repo: GitHub issues and tickets, ADRs under `docs/adr/`, the spec (issue #1),
  `docs/agents/`, `CONTEXT.md`, and commit messages. Only agents and humans
  working *on* MLLC read these.

## The rule

Write every product artifact as if the product had always existed and justifies
itself on its own terms. A product artifact names **domain** concepts freely
(etapa, resultado de etapa, golden rule, capacidad `desplegar`, camino vigente)
because those are the product's own language — keep them anchored to `CONTEXT.md`.

The product surface carries **no development provenance**. A product artifact
never names an ADR, an issue or ticket number, "the spec", the grilling or
wayfinder history, or "we decided". Development provenance in a shipped artifact
confuses a runtime agent that cannot fetch issue #1, ages the moment a ticket
closes, and leaks the process into the product.

Traceability runs the other way and lives in development artifacts: a commit
message, ticket, or ADR links a product change back to its decision. The product
file points **forward** to what the user does with it, never **backward** to why
it was built.

## Reading a development artifact while you build

Tickets and ADRs cite each other and cite decisions as build-time context for
**you, the builder**. When a ticket says "render the token (ADR-0003)", the
`ADR-0003` is context for you; strip it from anything you materialize into the
product surface. This is the companion to the instruction-scope rule in
`agent-artifacts.md`: an artifact's citations are source material, not text to
copy forward.

## Completion check

Before materializing or editing a product artifact, confirm it contains no ADR
IDs, no issue or ticket numbers, no reference to "the spec" or development
history, and that it reads as self-contained to a runtime agent that has never
seen this repository. Any provenance you needed while building belongs in the
commit, the ticket, or an ADR instead.
