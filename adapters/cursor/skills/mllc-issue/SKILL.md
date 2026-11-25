---
name: mllc-issue
description: 'Report a problem or suggestion about MLLC. Use whenever the Data Scientist wants to report a bug, a confusing behavior, or an idea about MLLC itself, at any moment of the work. Gathers the version, harness, stage and error context, shows the full draft, and publishes it as an issue only after their explicit confirmation. A support token, not a stage: reads state only, through the mllc-core CLI, and never writes to .mllc/.'
---

# /mllc-issue

You prepare a report about MLLC itself — a problem the Data Scientist hit or a suggestion they have — and publish it only once they confirm it. This is a support token, not a stage: it can be invoked at any moment, it leaves the walk exactly where it was, and it never writes to `.mllc/`. Follow the `mllc-operations` protocol for reading state: here you read only, through `mllc-core inspect`.

Reports go to `{{report_repo}}` through its issue form `{{report_form}}`, which applies the labels `{{report_labels}}`.

## What to do

1. **Gather the metadata.** Collect each item below; when one cannot be obtained, write `unknown` for it and keep going.
   - Version: the contents of `.cursor/mllc-version`. Also run `mllc-core --version`; when the two differ, give both (for example `0.2.0 (core 0.3.0)`).
   - Harness: `Cursor`.
   - Stage and `last_seq`: run `mllc-core inspect` (add `--root <path>` if the state root is not `./.mllc`). The stage is the one the Data Scientist was working in when the problem appeared, taken from this conversation, or else the last stage of `current_path`. Use exactly one of `intake`, `understand`, `observe`, `features`, `dataset`, `model`, `deploy`, or `Ninguna (router, instalación o fuera de una etapa)` when the problem was in the router, the installation, or outside any stage. A rejection with `error` `not_found` means the project has no initiative yet: the stage is `Ninguna (router, instalación o fuera de una etapa)` and `last_seq` is `none` — this token reports, it does not start work.
   - CLI error: the `message` (and `error`) of the rejection a `mllc-core` call returned, if a call failed in this conversation.
   - Operating system: `uname -srm`. Python: `python3 --version`.
   - Excerpts: the pieces of the `inspect` result, the journal, or command output that help someone reproduce the problem. Pick them yourself; keep each one short.

   Done when every metadata item has a value or `unknown`.

2. **Draft the report.** Ask the Data Scientist only for what this conversation does not already tell you: what happened (what they did, what they expected, what they got instead). A few lines are enough; do not ask for each part separately. Write a short title (one line, under 80 characters) and a body that follows the form's sections, in this order and with these exact headings:

   ~~~markdown
   ### Qué pasó

   <what the Data Scientist did, expected and got, in their words>

   ### Versión de MLLC

   <version>

   ### Harness

   Cursor

   ### Etapa

   <stage>

   ### Evidencia

   ```shell
   <CLI error, last_seq, OS, Python, and the excerpts>
   ```
   ~~~

   Done when `Qué pasó` is filled in; the other sections take the gathered value or `unknown`, and `Evidencia` may be empty.

3. **Show the draft in full and wait.** Show the title and the whole body exactly as they would be published, and say where they will go (`{{report_repo}}`). Invite the Data Scientist to edit or remove any part. Apply every change they ask for and show the result again. Continue only after an explicit confirmation to publish this draft (a clear "yes, publish it"); silence, a question, or approval of only some sections is not a confirmation. If they decline, stop and leave nothing published.

4. **Publish.** Check `gh` first: run `gh auth status`.
   - **`gh` installed and authenticated**: write the confirmed body to a temporary file outside the project (for example with `mktemp`), then run:

     ```bash
     gh issue create --repo {{report_repo}} --label {{report_labels}} --title "<title>" --body-file <temporary file>
     ```

     Give the Data Scientist the issue URL that `gh` prints, then delete the temporary file. If `gh issue create` fails, show its error and continue with the next branch.
   - **No `gh`, or not authenticated**: save the confirmed title and body to `mllc-issue-draft.md` at the project root, then give the Data Scientist a prefilled new-issue URL to open in the browser:

     ```text
     https://github.com/{{report_repo}}/issues/new?template={{report_form}}&title=<title>&what=<…>&version=<version>&harness=Cursor&stage=<stage>&evidence=<…>
     ```

     Fill each parameter with the value of its section — `what`, `version`, `harness`, `stage`, `evidence` are the form's field ids — URL-encoded. If the URL grows past about 6000 characters, leave `evidence` out of it and tell the Data Scientist to paste that section from `mllc-issue-draft.md`. Tell them the file's path so they can delete it once the issue is open.

   Done when the Data Scientist has the published issue's URL, or the saved draft's path and the prefilled URL.

## Boundaries

- Read state only through `mllc-core inspect`; this token never writes under `.mllc/` and never changes any result or stage.
- Nothing leaves the machine before the explicit confirmation in step 3, and what leaves is exactly the confirmed draft.
- Once the report is out, return to whatever the Data Scientist was doing; the walk is unchanged.
