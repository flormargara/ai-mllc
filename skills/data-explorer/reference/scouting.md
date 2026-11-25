# Scouting: bounded evidence for the orchestrator

Load this reference when a gate requires research rather than a closed metadata lookup. Each scout is
a subagent with a clean context that gathers evidence for one question. The orchestrator dispatches
the independent scouts together, waits for all of them, chooses the analysis, and owns durable
artifacts.

## Scout when

Scout source discovery or comparison, open concepts, uncertain semantic grain, new joins,
non-obvious partitions, dependent metadata checks, or planning for an open analysis. Stay direct for
a known-table `DESCRIBE`, latest-date lookup, or another closed check. Ambiguity converts a
direct check into scouting.

An unresolved material result triggers a follow-up scout. The orchestrator verifies nominated
sources but leaves broad discovery to scouts.

## Scout request

The subagent starts with no memory of this conversation, so the request carries everything it needs.
Fill every section; copy the Execution section as written, with `SKILL_DIR` resolved to an absolute
path.

```markdown
## Question
The exact evidence question.

## Known evidence
Caller statements, tables, SQL, columns, prior measurements, and cutoffs.

## Domain boundary
Allowed sources (files, schemas or tables). Name any permitted cross-domain source and the evidence authorizing it.

## Checks required
Source identity, columns/types, row cardinality, time coverage, join evidence, semantic meaning, or
supplied-document lookup.

## Positive anchors
Expected entities or values from the caller, such as ANDE or ESSAP. State `none` when absent.

## Stop conditions
Facts that produce Resolved, Follow-up required, or Blocked.

## Execution
You are the scout: settle every check above yourself with read-only probes, write no files, and
return only the Result contract below.
- Run each probe as one read-only statement through
  `python "<SKILL_DIR>/scripts/query_cli.py" "<SQL>" --max-rows 50` (`--format csv` for compact
  output). Preflight already passed.
- Use `DESCRIBE` and scoped `information_schema`; filter by the cutoff before aggregating; bound
  samples. Run dependent probes in sequence.
- If a probe fails, narrow it once (one source, a shorter date range, fewer columns); if it still fails,
  record the failed scope under Limitations and continue.
- Label each semantic claim by how you know it: `provenance=Confirmed` only when the caller, an
  column comment or data dictionary, or a supplied document states the meaning; `provenance=Observed` for what a
  probe measured. A join across domains stays `Blocked` until the caller or source-owned
  documentation confirms its lineage; matching IDs and plausible labels are observations.
- Return `Blocked` only for what a probe cannot settle: caller input, missing access, or a meaning no
  permitted source states.
```

Append the [Result contract](#result-contract) block to the request. The request is complete when the
scout can stop without interpreting the business result.

## Source and join acceptance

A source belongs to the domain when its owner or lineage is stated by the caller, metadata, or a
supplied document. Schema names provide a boundary hint, not proof of a relationship.

Before recommending a join, collect:

1. ownership or lineage for both sources;
2. key types and normalization;
3. uniqueness or fan-out on the complete joined key;
4. match and unmatched rates at a stated scope;
5. positive-anchor results;
6. contradictions with earlier sources.

Compatible IDs and plausible labels are observations, not lineage. A cross-domain numeric join stays
Blocked until the caller or source-owned documentation confirms it. Partial match rates do not cure
missing lineage.

## Semantic evidence

Permitted sources are:

1. caller statements, relayed verbatim with attribution;
2. column comments or a data dictionary owned by the source;
3. documents supplied or identified by the caller;
4. bounded measurements.

Sources 1 to 3 yield `provenance=Confirmed`. Measurements yield `provenance=Observed`. Column names
and measured patterns do not become business definitions without a confirming source.

Record each semantic claim as:

```text
- <claim> | provenance=Confirmed|Observed|None | resolution=Established|Hypothesis|Unknown
  source=<source and scope>
```

A material Hypothesis or Unknown produces `Follow-up required` or `Blocked`, not `Resolved`.

## Result contract

```markdown
# Scout result: <question>

**Status:** Resolved | Follow-up required | Blocked

## Sources
- `<source>` (file path or schema.table): owner, role, cutoff

## Mechanics
- Relevant columns/types: ...
- Row cardinality and scope: ...
- Time column and cutoff: ...

## Join evidence
- Domain/lineage: ...
- Keys and types: ...
- Uniqueness/fan-out: ...
- Match/unmatched rate: ...
- Positive anchors: ...
- Contradictions: ...

## Semantic claims
- Claim | provenance=... | resolution=... | source=...

## Unknowns and next action
- Material gap: ...
- Next bounded scout question or caller question: ...

## Limitations
- Failed or uninspected scope: ...

Return at most three candidates when ambiguity remains. Keep failed scopes and contradictions: they
constrain later choices. Return findings only: tool transcripts, probe SQL, raw rows, discarded
attempts, and private reasoning stay with you.
```

## Orchestrator merge

Before updating `SCOUT.md`:

- reject semantic promotion;
- reject joins missing domain evidence;
- preserve scope and cutoff for every measurement;
- merge repeated facts instead of appending copies;
- dispatch the named follow-ups together when statuses are `Follow-up required`;
- ask the caller or stop when status is `Blocked`.

The scout is complete when every requested check has evidence or a named material gap and the status
selects exactly one next action.
