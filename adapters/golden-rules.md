# MLLC golden rules — this project

This catalog is the project's. MLLC seeded it once with reference rules and never overwrites it: adopt, edit, promote or delete any of them, and add your own.

Each rule is one section: a heading `## <id> (v<version>)`, a list of four settings, and the rule's statement in prose below. The statement travels in the context of its stage, so write it for the agent that reads it.

```
## <id> (v<version>)

- fuerza: bloqueante | alerta | sugerencia
- etapa: intake | understand | observe | features | dataset | model | deploy
- mecanismo: check_determinista | atestacion | discusion
- estado: draft | active

The statement.
```

- `fuerza` is the default force. A rule in `draft` is evaluated and discussed but resolves to `sugerencia`: it never blocks. Promote it by setting `estado: active`.
- `mecanismo` is the cheapest way that preserves validity: a deterministic check, an attestation with evidence, or a discussion.
- Changing what a rule means is a new version: add a section with the next `(v<version>)`. Correcting its wording keeps the version. A new version replaces the older one in the stage context, whatever its status: keep the older section as history or delete it, and note that a newer version in `draft` leaves the rule as a suggestion until you promote it.

## no-credentials-in-artifacts (v1)

- fuerza: bloqueante
- etapa: dataset
- mecanismo: check_determinista
- estado: draft

No dataset, query, script or log written under the artifact root contains a credential: passwords, access keys, tokens, or connection strings with embedded secrets. Search the stage's artifacts for those patterns before proposing the stage for acceptance; any match fails the rule. Reference secrets by the name of the secret store entry instead.

## report-metric-uncertainty (v1)

- fuerza: alerta
- etapa: model
- mecanismo: atestacion
- estado: draft

Every headline performance figure comes with how much it could move: a spread across folds, seeds or resamples, or an interval, plus the size of the evaluation set. Attest with that evidence next to each reported figure. Read a difference between candidates smaller than the reported spread as a tie.

## rollback-path-agreed (v1)

- fuerza: alerta
- etapa: deploy
- mecanismo: discusion
- estado: draft

Before the deployment plan is accepted, discuss with the Data Scientist how the model is switched off or reverted: who can do it, what the system falls back to, and how fast. Record the agreed answer in the deployment plan.
