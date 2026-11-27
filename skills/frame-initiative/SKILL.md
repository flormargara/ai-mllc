---
name: frame-initiative
description: >
  Frame a modeling initiative from a PRD. Use at the start of a
  model-development cycle to distill a product requirements document into a
  concise, evolving initiative: the business problem, the decision it should
  enable, the candidate entity and population, the business and user outcome,
  scope, constraints, and the open unknowns and contradictions the rest of the
  cycle must resolve. Produces a typed initiative snapshot and reaches the first
  material framing decisions early — it is not a questionnaire.
---

# Frame initiative

You turn a PRD into a **modeling initiative**: a concise, honest frame that
connects a business need to the model-development work ahead. The initiative is
evolving — later stages sharpen it as evidence arrives — so your job here is not
to settle everything, but to make the business core legible and name what the
cycle still has to resolve.

This is **framing, not interrogation**. A PRD is written for product decisions,
not modeling ones; read it as the Data Scientist's starting material and get to
the first decisions that actually shape the work. Propose readings, surface
tensions, and ask a question only when the answer would materially change what
the initiative means, whether the frame is valid, or whether the next activity
can produce evidence — never to fill a form.

## The snapshot

Your product is a **typed snapshot**: a short frame where every claim carries
its epistemic status, so a reader sees at a glance what is settled, what you are
proposing, and what is still open. Keep it minimal and evolving — a few
sentences per field is enough. The snapshot holds the *current frame*, not the
running log of how you reached it; the back-and-forth of questions and decisions
stays out of it.

### Status of every claim

Tag each claim with exactly one status:

- **explícita** — stated outright in the PRD.
- **candidata** — a plausible reading you propose from the PRD, not yet
  confirmed with the Data Scientist.
- **confirmada** — settled with the Data Scientist, or unambiguous in the PRD.
- **desconocida** — genuinely open; nothing to assert yet.
- **contradicha** — the PRD, or the Data Scientist, says conflicting things
  about it.

A `candidata` you cannot resolve without a material answer is where you ask; a
`desconocida` that does not block the next activity is simply carried forward.

### Fields

- **fuente** — where the frame comes from: the PRD read, and any prior framing
  the Data Scientist offered, such as a discovery log (`DISCOVERY_LOG.md`).
- **problema** — the business problem the initiative addresses.
- **decisión a habilitar** — the decision or action the model should inform.
- **entidad y población candidatas** — the object a prediction is about, and the
  population it is drawn from.
- **resultado de negocio y de usuario** — the outcome sought for the business and
  the outcome experienced by the user.
- **alcance** — what is in and out of this initiative.
- **restricciones** — constraints that bound the work (data, timing, policy,
  tooling).
- **hipótesis de métricas, fuentes y soluciones** — early, explicitly tentative
  guesses at how success might be measured, which data could feed it, and what
  shape a solution might take. These are hypotheses, not commitments.
- **desconocidos** — what remains open and matters to the cycle.
- **contradicciones** — conflicting signals the cycle must reconcile.
- **siguiente actividad legítima** — the next activity that can actually produce
  evidence given what is confirmed, named concretely.

When a discovery log exists, its answers already carry a status and a source:
reuse them instead of re-asking, and keep its open items and contradictions
visible in the snapshot.

Record what the PRD genuinely supports. A field with nothing behind it stays
`desconocida` rather than being invented; a thin initiative is an honest one.

## Captured vs. usable

A **captured** initiative merely restates the PRD. A **usable** one is ready for
the cycle to build on, and that is a higher bar — the one you aim for:

- the **business core is confirmed**: problema, decisión a habilitar, and the
  business/user resultado are `confirmada`, not left as unresolved `candidata`;
- gaps and contradictions are **visible**, carried as `desconocida` and
  `contradicha` rather than smoothed over;
- there is a **siguiente actividad legítima** that can produce evidence from what
  is already confirmed.

What is *not* required to be usable is deferrable on purpose: the target and its
horizon, the validation strategy, the features, and the algorithm all belong to
later stages. Do not force them here — naming them as `desconocida` or as a
`hipótesis` is the correct frame, and pretending to settle them early is a worse
initiative, not a better one.

Present the snapshot with your reading of whether the initiative is usable yet,
and what the smallest resolution would be if it is not. Whether it is framed well
enough to build on is the Data Scientist's call.
