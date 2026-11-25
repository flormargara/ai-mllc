# Walking skeleton: manual acceptance evidence (issue #21)

This documents the Kiro end-to-end thread required by issue #21 as manual
acceptance evidence, per ADR-0006's split between the core's automated
pytest guarantees (CI) and the Kiro black-box walk (manual, not an
automated LLM test).

## What was run

In a clean git repository (not this one — a scratch sandbox with only a
`README.md` and `git init`):

1. `bash adapters/kiro/bootstrap.sh` — installed `mllc-core` (editable, from
   this repo's `core/`) and rendered the six `/mllc-*` steering files plus
   the `/mllc` router into `.kiro/steering/`.
2. Copied `examples/prd_next_best_product.md` into the sandbox.
3. Walked all six stages by following each rendered steering file's
   instructions literally, playing the Data Scientist role for the
   "explicit close" step: `mllc-core initialize` → `record-result` per
   stage → `decide` per stage, ending with `seleccionar` on `model`.

## Outcome

- `mllc-core inspect` at the end shows `next_recommended_stage: null` and a
  six-entry `current_path`, one per stage, ending in the `model` result
  with `selection: vigente`.
- The walk exercised the immutability/idempotency guarantees live, not
  just in pytest: two `record-result` calls were made with an incorrect
  `depends_on` (a placeholder string for `features`, and a stale upstream
  id for `dataset`). Both were closed with `decide --decision descartar`
  instead of being edited — journal entries are immutable, so the fix is a
  new `record-result` + `decide aceptar`, not a rewrite. `inspect` shows
  the discarded results as `selection: descartado` and the corrected ones
  as `vigente`, and `next_recommended_stage` correctly reopened the
  affected stage in between.
- No step in the walk wrote to `.mllc/` directly; every mutation went
  through `mllc-core` subcommands as required by ADR-0006's mutation
  frontier.
- The final `mllc-core inspect` JSON captured during the run:

  ```json
  {
    "initiative_id": "initiative_48b90da6cb13",
    "current_path": [
      "result_25596c6e8a2e",
      "result_5336840a15b9",
      "result_a1bc90bd7bb9",
      "result_e581e830bc2c",
      "result_b84252d8136c",
      "result_63a1eff94c4b"
    ],
    "next_recommended_stage": null
  }
  ```

## Scope note

This run was driven directly against the `mllc-core` CLI, following the
rendered steering files' instructions as a script, rather than inside an
interactive Kiro chat session invoking `/mllc-intake` etc. token by token.
The steering files themselves are the actual product surface and are
invocable as slash commands once rendered (confirmed: Kiro discovers any
`inclusion: manual` steering file under `.kiro/steering/` as a `/<filename>`
slash command); this record captures the CLI-level walk they drive, which
is the part `mllc-core`'s pytest suite cannot exercise end-to-end because
it spans multiple stage closes and human decisions in sequence.

## Optional deployment continuation (issue #40)

ADR-0005 keeps this walking skeleton's terminal at the Modeling close and
extends it with an **optional** downstream continuation that exercises
`/mllc-deploy` to the two-part close by attestation. The continuation does
not alter the terminal above: "model evaluated, not deployed" stays a
legitimate final state, and the six-stage walk is unchanged.

When the Data Scientist chooses to continue after a Modeling close with a
selected solution:

- `/mllc-deploy` becomes reachable (the router offers it as
  `optional_next_stage`, never pushing it) and authors a deployment result
  that depends on the current `model` result.
- The stage closes in **two parts**: the Data Scientist accepts the plan
  and artifacts (`aceptar` → the result's derived selection is `aceptado`),
  and then **attests** that the external deployment happened and was
  confirmed (`atestar` → `vigente`). Acceptance alone never makes it
  current.
- The external terminal step — running the productive DAGs, cutover,
  approvals — lives outside the agent's power and is **mocked/attested** in
  the seam: it is stood in by the Data Scientist's attestation, never
  executed by the agent.
- The continuation persists under `.mllc/` as a new revision on top of the
  cumulative model, reusing the existing selection states (`aceptado`,
  `vigente`) with no new state introduced.

Unlike the six-stage walk above, this continuation is not recorded here as
a one-off CLI run: it is pinned reproducibly in CI by
`test_optional_deploy_continuation_closes_in_two_parts_by_attestation` and
`test_deploy_is_unreachable_without_a_selected_model_handoff` in
`adapters/kiro/wrapper/tests/test_adapter_boundary.py`, driven through the
`mllc-kiro` adapter the same black-box way (the second pins the handoff
prerequisite: without a selected-model close, deployment is neither offered
nor recordable). The interactive token-by-token `/mllc-deploy` walk stays a
human black-box acceptance, while the adapter-level journey it drives is
the reproducible check.

