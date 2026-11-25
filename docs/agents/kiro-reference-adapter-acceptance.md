# Kiro reference adapter: manual acceptance evidence (issue #26)

This records the black-box acceptance for the reference-quality Kiro
adapter required by issue #26. It complements the walking-skeleton
evidence in `walking-skeleton-manual-acceptance.md`: the same journey is
re-run against the deepened adapter, and the new adapter-boundary
guarantees are covered by an automated suite in CI.

## What the reference adapter renders

`bash adapters/kiro/bootstrap.sh`, run in a clean git repository, installs
both `mllc-core` and its thin wrapper `mllc-kiro`, and renders the canonical
surface to three Kiro native primitives:

- `.kiro/steering/` — the effective constitution (always loaded), the six
  `/mllc-*` stage tokens, and the `/mllc` router (manual inclusion).
- `.kiro/agents/mllc.json` — the MLLC agent, which loads the effective
  constitution via `file://` and the operations skill via `skill://`, and
  scopes its tools to reading files and running the wrapper.
- `.kiro/skills/mllc-operations/` — the operations protocol skill: the
  single source of truth for how the surface reaches the core and handles
  its envelopes.

The rendered tree observed after bootstrap:

```
.kiro/agents/mllc.json
.kiro/skills/mllc-operations/SKILL.md
.kiro/steering/mllc-constitution-local.md
.kiro/steering/mllc-constitution.md
.kiro/steering/{mllc,mllc-intake,mllc-understand,mllc-observe,mllc-features,mllc-dataset,mllc-model}.md
```

## The wrapper translates rejections, it does not implement them

`mllc-kiro` calls the same deterministic core the direct pytest suite
uses, and reshapes each response into a uniform envelope. A structured
core rejection becomes a `recoverable` envelope carrying the cause and
suggested next steps, never a stack trace and never success. Observed for
an out-of-order transition:

```json
{
  "status": "recoverable",
  "operation": "record-result",
  "kind": "conflict",
  "message": "cannot record a result for stage 'model': its predecessor stage 'dataset' has no accepted or selected result yet",
  "suggested_actions": ["Run inspect ...", "If a stage is out of order, close its predecessor first ..."]
}
```

## The black-box walk still passes

Driving intake → understand → observe → features → dataset → model through
`mllc-kiro` (recording a fixture-depth result per stage, closing the first
five with `aceptar` and the last with `seleccionar`), the final
`mllc-kiro inspect` shows the walk complete:

- `next_recommended_stage` is `null`;
- `current_path` has six entries, one per stage;
- the `model` result's derived `selection` is `vigente`;
- the journal holds thirteen immutable entries (one initiative, six
  results, six decisions).

No step wrote to `.mllc/` directly; every mutation went through the
wrapper into the core. `test_full_journey_through_the_adapter_reaches_a_selected_solution`
runs this same six-stage walk through the adapter in CI, so the journey is
a reproducible check, not only a one-off observation.

## Automated boundary guarantee

`adapters/kiro/wrapper/tests/test_adapter_boundary.py` (run in CI by
`.github/workflows/adapter-tests.yml`) holds the adapter to its mutation
frontier: it cannot skip a transition, cannot land a declared dependency
through a rejected write, cannot close a result the core never recorded,
cannot set selection or validity through opaque content, and exposes only
the core's logical operations. Each rejected attempt leaves the journal
unchanged.

## Scope note

This record's `.mllc/`-level figures come from driving the `mllc-kiro` CLI
directly, following the rendered steering as a script, rather than from an
interactive Kiro chat invoking the tokens one by one. The rendered
steering, agent, and skill are the product surface; the interactive
token-by-token walk stays a human black-box acceptance, while the
CLI-level journey it drives is pinned by the reproducible test above.
