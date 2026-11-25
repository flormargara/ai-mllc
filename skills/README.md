# Nuclear skills — shared source

The nuclear skills that carry each MLLC stage's scientific work. One folder per
skill, each with a `SKILL.md`. These bodies are harness-agnostic: the same skill
runs unchanged on any harness.

Every harness adapter provisions these same skills into its own native location
(`.kiro/skills/`, `.cursor/skills/`). The adapters' provisioners read from here;
no adapter ships its own copy. The surface skills that name a harness's native
primitive (the `/mllc` router, the stage tokens, the operations protocol, the
metacontract) stay per-adapter and live under each adapter directory.

A stage's binding configuration (`mllc-bindings.json`) names which of these
skills is nuclear for the stage and which are support. Changing a binding is a
project edit; it never reshapes a skill here.
