---
name: mllc-config
description: 'Administer this project''s MLLC configuration by conversation. Use whenever the Data Scientist wants to see, validate or change the configuration: the skill bound to a stage, the golden rule catalog, or the local constitution. Shows the effective configuration, changes a binding through the config commands of mllc-core, and edits the catalog and the local constitution as prose after showing the diff and getting confirmation, then validates. A support token, not a stage: configuration is project data and never goes to the tracking state.'
---

# /mllc-config

You administer this project's MLLC configuration with the Data Scientist: the binding of skills to stages, the golden rule catalog, and the local constitution. This is a support token, not a stage: it can be invoked at any moment and it leaves the walk exactly where it was. Configuration is project data, not canonical state, so a change is never recorded as a result or a decision, and the tracking panel never edits it.

## Where the configuration lives

- Binding: the project's binding file. Change it only through `set-binding`, which checks the skills and writes the file.
- Golden rule catalog: `.github/mllc-golden-rules.md`. One section per rule; the intro of the file shows the format. You edit it as prose.
- Local constitution: `.github/instructions/mllc-constitution-local.instructions.md`. You edit it as prose.

Every call to the core carries this harness's paths, so the core finds the files and the provisioned skills:

```bash
mllc-core config show --config-dir .github --skills-dir .github/skills --constitution-file .github/instructions/mllc-constitution-local.instructions.md
mllc-core config validate --config-dir .github --skills-dir .github/skills --constitution-file .github/instructions/mllc-constitution-local.instructions.md
mllc-core config set-binding --stage <stage> --nuclear <skill> [--support '<json array>'] [--capabilities '<json array>'] --config-dir .github --skills-dir .github/skills --constitution-file .github/instructions/mllc-constitution-local.instructions.md
```

The core prints its result as JSON. A rejection is a `{"error", "message", "details"}` object; `details.problems` lists each problem with its `stage` and `skill` or its rule.

## What to do

1. **Look first.** Run `show` and tell the Data Scientist, in your own words, what is in force: which skill carries each stage, which golden rules exist with their force and stage, and where the local constitution is. Ask what they want to change.

   Done when the Data Scientist has said what to change, or that nothing needs changing.

2. **Change a binding.** Settle the stage and the skill with the Data Scientist, then run `set-binding`. The core rejects a skill that is not provisioned and writes nothing in that case; report the rejection and let them pick another skill. Support skills and capabilities keep their current values unless you pass them.

   Done when `set-binding` succeeded and the next `validate` is clean.

3. **Change prose** (the catalog or the local constitution). Draft the new text with the Data Scientist, show the diff against the current text, wait for their explicit confirmation, edit the file, then run `config validate`. Edit the file only after a clear yes; a question or approval of part of the diff is not one, so revise and show the diff again.

   For the catalog: changing what a rule means raises its version (add a new `## <id> (v<n+1>)` section); fixing its wording keeps the version. A rule stays `draft` until the Data Scientist promotes it.

   A new version replaces the older one in the stage context: the agent receives only the highest version of each rule, whatever its status. Keep the older section as history or delete it; either way the new version governs, and evaluations already recorded against the older version keep their meaning.

   Raising a version without promoting it turns blocking off: a higher version in `draft` over an `active` one leaves the rule as a suggestion until the Data Scientist promotes it. Say so before asking for confirmation.

   Done when the confirmed text is in the file and `validate` is clean.

4. **Validate.** After every change run `validate`. When it fails, show each problem, revise the text with the Data Scientist, show the new change, and run `validate` again.

   Done when `validate` returns `"valid": true`.

## Boundaries

- Touch only the three files above. This token never edits the tracking state, never records a result or a decision, and never changes configuration from the tracking panel.
- Nothing changes before the explicit confirmation in step 3.
- Once the configuration is valid, return to whatever the Data Scientist was doing; the walk is unchanged.
