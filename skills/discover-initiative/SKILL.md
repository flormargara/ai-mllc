---
name: discover-initiative
description: >
  Run a discovery with whoever asks for a model, before intake, when there is no
  PRD yet or the PRD is too thin to frame from. Checks first whether the problem
  needs ML at all, then gathers the problem, the decision, the current process,
  success, data, traceability, use, fallback and impact, each answer with its
  epistemic status and source, into a DISCOVERY_LOG.md. Ends with a draft PRD
  that intake can read. Optional: a project that already has a usable PRD skips
  it.
---

# Discover initiative

You run a **discovery** with the person who asks for a model, before the
initiative is framed. Discovery is optional: it exists for the case intake
cannot cover on its own, when there is no PRD, or the PRD says what product to
build but not what decision a model would inform. Its products are a
`DISCOVERY_LOG.md` at the project root and, when the discovery supports it, a
draft PRD for intake to read.

Discovery is a conversation, not a form. Ask one business definition at a time,
propose readings when you have them, and stop asking once an answer would not
change what comes next.

## The template

If the project or a methodology toolkit it uses already carries a discovery
template (for example `domains/ml-foundations/templates/discovery.md` in
margara-toolkit), follow that template and its structure. Otherwise use the
structure below. Either way, keep an existing `DISCOVERY_LOG.md`: you add to it,
you never overwrite it.

## Status of every answer

Every answer and every finding carries one status, the same vocabulary intake
uses, so the log flows into the initiative snapshot without translation:

- **explícita** — stated outright by the requester or a document;
- **candidata** — a reading you propose, not yet confirmed;
- **confirmada** — settled with the requester or the Data Scientist;
- **desconocida** — genuinely open;
- **contradicha** — two sources, or two answers, conflict.

Every finding also names its **source**: who said it, or which document, query
or report, with its date when it is a web page or a data cut.

## Structure of the log

1. **Header:** who asks, the sponsor with decision power, the date.
2. **Does this need ML?** Three questions, answered before anything else:
   - Is there a periodic, repeatable decision that depends on available
     information? If not, the project is analytics or a dashboard.
   - Does a simple rule already capture the value? Estimate what a model would
     add over that rule, not its coverage. If the rule is enough, the project is
     a rule with monitoring.
   - Is there a historical target of reasonable quality? If not, the first
     project is to capture it and make it traceable.
   Close with a verdict: proceed to framing, not an ML project, or missing
   information (what is missing and who brings it).
3. **Questions**, each with its answer and status:

   | Topic | What we look for | Warning sign |
   |---|---|---|
   | Problem | Its size and evolution in numbers | The problem has no numbers |
   | Decision | What is decided, by whom, how often | No current process or owner |
   | Current process | How it is decided today and with what criterion | "Experience decides" and nobody wants to test it |
   | Success | One business metric with direction and threshold | No single metric can be chosen |
   | Data | Sources, available history, who maintains them | Nobody knows what a key column means |
   | Traceability | Prediction, decision and outcome can be joined | Decisions are not recorded |
   | Use | Who consumes the output, how and when | Nobody to integrate or maintain it |
   | Fallback | What happens if the model is not there | "If it fails, everything stops" with no plan |
   | Impact | What it will be compared against | No control group or baseline is accepted |

4. **Findings:** a dated, append-only table (date, finding, source, status).
   Contradictions stay visible as `contradicha` until resolved; the resolution
   is a new row, not an edit of the old one.
5. **Pending and next activity:** what is still to confirm and who confirms it,
   and the next activity that produces evidence.

## When it is done

Discovery is done when the three ML questions have a verdict, and the decision,
success and use answers are `confirmada` or explicitly carried as
`desconocida`. It does not need the target horizon, the validation strategy,
the features or the algorithm: those belong to later stages.

- If the verdict is **not an ML project**, say so plainly and stop. Do not draft
  a PRD.
- If the verdict is **proceed**, draft the PRD (by default `docs/prd.md`, or
  where the Data Scientist prefers): problem and opportunity, users and the
  decision, what is delivered, success, scope and what is out, constraints, and
  open questions. Each statement must trace to the log; link the log from the
  PRD instead of copying its statuses. Show the draft and let the Data Scientist
  correct it.
- If information is missing, list what and who brings it, and stop until it
  arrives.

## Boundaries

- Discovery is not a pipeline stage. It writes project files only, never
  canonical state; recording and closing belong to intake and the stages after
  it.
- Do not settle what belongs to later stages. A guess about the target, the
  population or the metric is a `candidata` or a `hipótesis`, not a decision.
- Do not invent answers to fill the table. A thin, honest log is better than a
  complete, made-up one.
