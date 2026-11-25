// What the dashboard shows, worked out from the loaded data (see `data.js`).
// Plain functions over plain data: no DOM, no fetching.
//
// A target names what a viewer shows:
//   { kind: "result", stage, ref: <result id> }
//   { kind: "file",   stage, ref: <artifact path> }
//   { kind: "stage",  stage, ref: "" }            a stage with no result yet
// `keyOf(target)` is its stable identity and `targetOf(key)` reads it back.

import { STAGE_LABELS } from "../helpers.js";

const FIRST_STAGE = "intake";

export const resultTarget = (stage, resultId) => ({ kind: "result", stage, ref: resultId });
export const fileTarget = (stage, path) => ({ kind: "file", stage, ref: path });
export const stageTarget = (stage) => ({ kind: "stage", stage, ref: "" });

export function keyOf(target) {
  return target ? `${target.kind}|${target.stage}|${target.ref}` : null;
}

/** The target a key names, or null when it names none. The ref may contain `|`. */
export function targetOf(key) {
  if (typeof key !== "string") return null;
  const [kind, stage, ...rest] = key.split("|");
  const ref = rest.join("|");
  if (!Object.hasOwn(STAGE_LABELS, stage ?? "") || rest.length === 0) return null;
  if (kind === "stage") return ref === "" ? stageTarget(stage) : null;
  if (kind === "result") return ref ? resultTarget(stage, ref) : null;
  if (kind === "file") return ref ? fileTarget(stage, ref) : null;
  return null;
}

const newestFirst = (a, b) => String(b.recorded_at ?? "").localeCompare(String(a.recorded_at ?? ""));

/** A stage's current result, else its most recent one, else null. */
export function mainResult(stageData) {
  const results = stageData?.results ?? [];
  return results.find((r) => r.selection === "vigente") ?? [...results].sort(newestFirst)[0] ?? null;
}

/** The figures of the KPI strip. */
export function kpiFigures(data) {
  const stages = data.state.stages;
  const decisions = data.timeline.filter((e) => e.kind === "decision_recorded");
  return {
    next: data.state.next_recommended_stage ?? null,
    onPath: stages.filter((s) => s.on_path).length,
    stageCount: stages.length,
    results: stages.reduce((n, s) => n + (Number.isFinite(s.result_count) ? s.result_count : 0), 0),
    current: stages.filter((s) => s.current_result_id).length,
    decisions: decisions.length,
    lastDecision: decisions.at(-1) ?? null,
    blockers: data.state.blockers ?? [],
  };
}

/**
 * What the list shows for a stage: its results (the current one first, then
 * the most recent), every decision on them (most recent first) and its files
 * (referenced ones in the order received, then the unreferenced ones).
 */
export function stageEntries(data, stage) {
  const stageData = data.stages[stage] ?? { results: [], artifacts: [] };
  const results = [...stageData.results].sort((a, b) =>
    (b.selection === "vigente") - (a.selection === "vigente") || newestFirst(a, b));
  const decisions = stageData.results
    .flatMap((result) => (result.decisions ?? []).map((decision) => ({ decision, result })))
    .sort((a, b) => newestFirst(a.decision, b.decision));
  const files = [
    ...stageData.artifacts.filter((a) => a.origin !== "unreferenced"),
    ...stageData.artifacts.filter((a) => a.origin === "unreferenced"),
  ];
  return { results, decisions, files, truncated: stageData.truncated === true };
}

/** The journal, most recent entry first. */
export function historyEntries(data) {
  return [...data.timeline].reverse();
}

/** What choosing a stage opens: its main result, or the stage itself when it has none. */
export function targetForStage(data, stage) {
  const result = mainResult(data.stages[stage]);
  return result ? resultTarget(stage, result.result_id) : stageTarget(stage);
}

/** What the viewer shows first: the chosen stage's main result, else the next recommended stage's. */
export function initialTarget(data, chosenStage) {
  return targetForStage(data, chosenStage ?? data.state.next_recommended_stage ?? FIRST_STAGE);
}

/**
 * The data behind a target: `{ target, stageData, result, artifact, producer }`.
 * `result` (for a result) or `artifact` (for a file) is null once it is gone.
 */
export function resolveTarget(data, target) {
  const stageData = data.stages[target.stage] ?? null;
  const results = stageData?.results ?? [];
  const resolved = { target, stageData, result: null, artifact: null, producer: null };
  if (target.kind === "result") {
    resolved.result = results.find((r) => r.result_id === target.ref) ?? null;
  } else if (target.kind === "file") {
    resolved.artifact = stageData?.artifacts.find((a) => a.path === target.ref) ?? null;
    const producerId = resolved.artifact?.origin === "unreferenced" ? null : resolved.artifact?.result_id;
    resolved.producer = producerId ? results.find((r) => r.result_id === producerId) ?? null : null;
  }
  return resolved;
}

/** The files of a stage that a result references. */
export function filesOf(stageData, resultId) {
  return (stageData?.artifacts ?? []).filter((a) => a.origin !== "unreferenced" && a.result_id === resultId);
}
