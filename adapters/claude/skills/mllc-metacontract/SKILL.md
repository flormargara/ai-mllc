---
name: mllc-metacontract
description: 'The MLLC stage metacontract — the shared shape every pipeline stage specializes (contract declaration, result envelope, engineered context, and the work loop). Load whenever driving an MLLC stage, to follow the shared contract shape, the result envelope, and the work loop a stage contract points back to.'
---

# MLLC stage metacontract

Every stage of the MLLC pipeline runs the same shape. This is that shape: the common, lightweight contract each stage specializes. A stage contract fills in what is specific to its stage and points back here for everything shared; it never restates this document, and it never competes with it. Read this whenever you drive a stage.

The effective constitution outranks any contract; a contract outranks a golden rule; a golden rule outranks a recorded result. This metacontract sits under the constitution: it says how contracts are written, not what any stage decides.

## What every stage contract declares

A stage contract is a declaration, not a checklist. It states:

- **Identity and central question** — the stage's purpose in one line, and the one question closing it answers.
- **Applicability and variants** — the problem shapes it covers by default, and the named variants that extend it (for example a supervised default with unsupervised, ranking, or causal variants). A variant adds to the contract; it does not fork the core.
- **Inputs** — the mandatory prerequisites (which upstream result must be closed), the desirable context that sharpens the work, and the exact upstream versions consumed (the result ids declared in `depends_on`).
- **Capabilities and recommended bindings** — the abstract capabilities the stage needs, and the skills recommended to satisfy them. See *Capabilities and bindings* below.
- **Result envelope** — the stage points here; the shared shape lives in *The result envelope* below.
- **Stage payload** — the stage-specific scientific content the envelope carries. The contract describes it as observable behavior, never as a rigid field-by-field schema.
- **Material decisions reserved to the Data Scientist** — the choices the agent presents rather than settles.
- **Invariants and closing conditions** — what stays true throughout, and what closes the stage.
- **Golden-rule resolution points** — where in the stage a blocking rule is expected to fire and be resolved before work continues.
- **Context handoff** — what the stage consumes from upstream and what it hands the next stage.

A contract defines the **expected result** as observable behavior plus the envelope below — not a field-by-field schema. The literal detail belongs to the skill that does the work.

## Capabilities and bindings

- A contract declares **capabilities**: abstract slots such as "investigate sources" or "run experiments". A capability names work to be done, never a skill.
- A **skill is a binding** that satisfies one or more capabilities. A capability admits several candidate skills. The effective binding comes from the project's **binding configuration** (`.claude/mllc-bindings.json`), which maps each stage to the nuclear skill that carries its work and the support skills it may call; the Data Scientist may override it. **Substituting a binding never changes the contract or the expected result** — same envelope, same closing conditions, different muscle.
- **Every stage runs its scientific work through a bound nuclear skill.** No stage is an exception, however light: a thin stage produces a thin result through its skill, but it still runs through one. The framework never produces a stage's scientific work itself.
- The framework **provisions** the skills: it materializes them into the harness's native location (on Claude Code, `.claude/skills/`, one folder per skill), so the Data Scientist never installs or authors the skills MLLC uses. Other harnesses render the same skills into their own native location.

## Engineered context

The framework invokes the bound skill inside an **engineered context** it composes and hands over. The context aligns the skill with the authority and the current state; it carries no journal path, no internal state format, and no propagation logic. It holds:

- the **authority order** the skill works under (effective constitution, then stage contract, then golden rule, then stage result), delivered through the harness's own context mechanism;
- the **result envelope** the skill fills (the shared fields below);
- the **effective golden rules** for the stage, each with the force the core resolved from the catalog;
- a **narrow projection of the current state**: the relevant current results, the upstream result the stage consumes, what is blocked, what awaits a Data Scientist decision, and what a change left needing review. Prior history and opaque payloads are recovered on demand, not pushed into every invocation.
- the **artifact location** where the stage's skill persists its outputs. Where an artifact lives is the framework's decision, not the skill's, so the location travels in this context rather than being invented by a skill — a verbatim skill that produces artifacts (for example `athena-lake-explorer` in investigation mode) is handed its output directory instead of guessing one. The harness adapter owns the layout and injects it, so the core stays agnostic of where artifacts go. A nuclear skill takes its location from the context and passes it to any support skill it invokes; a support skill never chooses where to write.

The skill produces the scientific work and presents a **typed request** — record a result, decide, or record a rule evaluation. It does not choose its own alignment, and it never writes canonical state: only the core registers the request, resolves the force, and applies validity and dependency effects. A request the core refuses returns as a recoverable rejection with the state unchanged.

## The result envelope

Whatever skill does the work, every stage records the **same structured frontier**, versioned with the project's state schema. These fields ride in the recorded result, and the core validates them:

- **conclusion** — what the stage concludes.
- **interpretation** — how to read the evidence.
- **recommendation** — how the stage proposes to continue.
- **evidence** — the summarized basis for the conclusion.
- **assumptions** — what the conclusion rests on.
- **limitations** — what bounds the result.
- **unknowns** — what remains open.

Two more parts complete the envelope but are recorded apart from these fields, so a binding can never write them as if they were its own output:

- **Data Scientist decision** — attributed to the Data Scientist and recorded when the stage closes, through a separate decision, not written by the agent.
- **references** — optional pointers to artifacts (by location) and the exact upstream results consumed, carried in the result header.

Every field above is **optional**. Record what the stage genuinely produced; a thin stage records a thin envelope. When a field is present it must have the shape the core expects, so a malformed envelope is refused before anything is written.

The envelope is the common frontier; the stage payload rides alongside it as opaque content. The core carries the payload verbatim and never turns it into a universal schema. This is why swapping a binding leaves the core's contract untouched.

## Artifacts are proportional and optional

References to artifacts are **optional and proportional**, and they point at an artifact by its location. No stage creates a file only to satisfy the contract. Recording a reference stores where the artifact is; it does not copy the artifact into the state root, hash it, or verify that the content behind the location stays the same. When a stage does produce an artifact, it writes it under the location the engineered context assigns (see *Engineered context*), never a path the skill invents.

## The work loop

There is no separate `plan` phase. Every stage token runs the same short loop instead of a plan-then-execute split:

```text
orientar → explicitar el objetivo inmediato → ejecutar → presentar evidencia e interpretación → decidir → registrar → recomendar
```

- **Orientar.** Read `mllc-core inspect` (or the engineered context) to recover where this stage and its upstream dependency stand before doing anything else.
- **Explicitar el objetivo inmediato.** State in one or two sentences what this invocation is about to do. When the Data Scientist's intent is already clear from what they asked, state the objective and start — this does not require a question, and it is not a planning phase: it is a one-line checkpoint before autonomous work begins.
- **Ejecutar.** Do the heavy work autonomously: run the bound skill, queries, analysis. Decide operational and banal matters (query shape, formatting, which tool call to make next) without stopping to ask.
- **Presentar evidencia e interpretación.** Show what was found and what it means before asking for a decision — never a bare "done".
- **Decidir.** The Data Scientist decides — accept, accept conditionally, return for revision, or discard (or select, for the terminal stage; or, for the optional deployment stage, accept the plan and then attest the external deployment). The agent never closes a stage on its own.
- **Registrar.** Record the result and the decision through `mllc-core`, never by writing `.mllc/` directly.
- **Recomendar.** Point at the next recommended stage or action.

Work autonomously between these checkpoints, but stay interruptible: the Data Scientist can observe, question, and redirect the approach, sources, assumptions, queries, code, evidence, or interpretation at any point during execution, not only at the decision checkpoint. Low friction hides the mechanical bookkeeping of state and agent plumbing; it never hides the scientific work or the reasoning behind it. If the Data Scientist interrupts or asks "why", pause and explain the current step honestly rather than deferring the question to the next checkpoint.

## The skill catalog and how it grows

The initial catalog is **bounded**: one nuclear skill per stage, plus the support skills the cycle genuinely needs. It grows by explicit, versioned opt-in — a project adopts a new skill deliberately. There is no global catalog and no automatic sharing of learning between projects. A new skill honors this envelope and the stage's meaning; it never redefines what a stage decides, and it never smuggles its own thresholds in as if they were constitutional. The contracts and the golden rules stay the authority.

A catalog skill reaches the project in one of two ways:

- **Adopted skill.** MLLC maintains it and has written it for the flow. It takes what it needs from the engineered context — where its outputs go, what the project did before MLLC — and leaves the stage's closing and the next stage to the stage contract and the Data Scientist.
- **Skill bound as it stands.** A verbatim copy, or a skill the Data Scientist generates or needs. It is provisioned unchanged, and everything that aligns it travels only in the engineered context and the operations protocol.

Either way, the envelope a skill fills, the typed request it ends in, and the role it plays travel in the engineered context and the operations protocol, not in the skill. A stage contract only declares its binding; the alignment is the framework's.
