import assert from "node:assert/strict";
import { test } from "node:test";

import {
  fileTarget, historyEntries, initialTarget, keyOf, kpiFigures, mainResult, resolveTarget, resultTarget, stageEntries,
  stageTarget, targetForStage, targetOf,
} from "../../src/mllc_ui/static/js/dashboard/model.js";

const STAGES = ["intake", "understand", "observe", "features", "dataset", "model", "deploy"];
const STATUS = {
  intake: "current", understand: "current", observe: "current",
  features: "needs_review", dataset: "off_path", model: "needs_review", deploy: "exploring",
};
const COUNTS = { intake: 1, understand: 1, observe: 1, features: 1, dataset: 2, model: 1, deploy: 1 };

function result(id, overrides = {}) {
  return {
    result_id: id, recorded_at: "2025-03-01T10:00:00Z", selection: "vigente", validity: "valido",
    depends_on: [], envelope: {}, decisions: [], rule_evaluations: [], ...overrides,
  };
}

function artifact(path, overrides = {}) {
  return { path, name: path.split("/").at(-1), label: null, origin: "referenced", state: "found", result_id: "r1", ...overrides };
}

/** The demo's shape: three current stages, two blocked, eight results and eight decisions. */
function demo() {
  const state = {
    initiative_id: "initiative_x",
    stages: STAGES.map((stage) => ({
      stage, status: STATUS[stage], on_path: STATUS[stage] === "current", is_next: stage === "features",
      result_count: COUNTS[stage], current_result_id: STATUS[stage] === "current" ? `r-${stage}` : null,
    })),
    next_recommended_stage: "features",
    blockers: [{ result_id: "r-features", stage: "features" }, { result_id: "r-model", stage: "model" }],
  };
  const timeline = [
    { seq: 1, kind: "initiative_created", stage: null },
    ...Array.from({ length: 8 }, (_, i) => ({
      seq: i + 2, kind: "decision_recorded", stage: STAGES[i % 7], decision: i === 7 ? "seleccionar" : "aceptar", result_id: "x",
    })),
    { seq: 10, kind: "rule_evaluation_recorded", stage: "features" },
  ];
  const stages = Object.fromEntries(STAGES.map((stage) => [stage, {
    summary: state.stages.find((s) => s.stage === stage), results: [], artifacts: [], truncated: false,
  }]));
  return { phase: "ok", state, stages, timeline };
}

test("the KPI figures are the next stage, results, decisions and blockers", () => {
  const k = kpiFigures(demo());
  assert.equal(k.next, "features");
  assert.equal(k.onPath, 3);
  assert.equal(k.stageCount, 7);
  assert.equal(k.results, 8);
  assert.equal(k.current, 3);
  assert.equal(k.decisions, 8);
  assert.equal(k.lastDecision.decision, "seleccionar");
  assert.deepEqual(k.blockers.map((b) => b.stage), ["features", "model"]);
});

test("with no decision and no next stage the figures say so", () => {
  const d = demo();
  d.timeline = [];
  d.state.next_recommended_stage = null;
  const k = kpiFigures(d);
  assert.equal(k.next, null);
  assert.equal(k.decisions, 0);
  assert.equal(k.lastDecision, null);
});

test("a stage's main result is the current one, else the most recent", () => {
  const stageData = (results) => ({ results });
  assert.equal(mainResult(stageData([
    result("old", { selection: "sustituido", recorded_at: "2025-03-02T00:00:00Z" }),
    result("cur", { selection: "vigente", recorded_at: "2025-03-01T00:00:00Z" }),
  ])).result_id, "cur");
  assert.equal(mainResult(stageData([
    result("a", { selection: "descartado", recorded_at: "2025-03-01T00:00:00Z" }),
    result("b", { selection: "en_exploracion", recorded_at: "2025-03-03T00:00:00Z" }),
    result("c", { selection: "sustituido", recorded_at: "2025-03-02T00:00:00Z" }),
  ])).result_id, "b");
  assert.equal(mainResult(stageData([])), null);
  assert.equal(mainResult(undefined), null);
});

test("a stage lists its results with the current first, then its decisions, then its files", () => {
  const d = demo();
  d.stages.model.results = [
    result("old", { selection: "sustituido", recorded_at: "2025-03-03T00:00:00Z",
      decisions: [{ decision: "sustituir", recorded_at: "2025-03-04T00:00:00Z" }] }),
    result("cur", { selection: "vigente", recorded_at: "2025-03-01T00:00:00Z",
      decisions: [{ decision: "aceptar", recorded_at: "2025-03-02T00:00:00Z" }] }),
    result("mid", { selection: "descartado", recorded_at: "2025-03-02T00:00:00Z" }),
  ];
  d.stages.model.artifacts = [
    artifact("m/z_sin.md", { origin: "unreferenced", result_id: null }),
    artifact("m/b.png"),
    artifact("m/a_falta.md", { state: "missing" }),
    artifact("m/a_otro.md", { origin: "unreferenced", result_id: null }),
  ];
  const entries = stageEntries(d, "model");
  assert.deepEqual(entries.results.map((r) => r.result_id), ["cur", "old", "mid"]);
  assert.deepEqual(entries.decisions.map((x) => [x.decision.decision, x.result.result_id]), [["sustituir", "old"], ["aceptar", "cur"]]);
  assert.deepEqual(entries.files.map((a) => a.path), ["m/b.png", "m/a_falta.md", "m/z_sin.md", "m/a_otro.md"]);
});

test("the history lists the journal with the most recent entry first", () => {
  assert.deepEqual(historyEntries(demo()).map((e) => e.seq), [10, 9, 8, 7, 6, 5, 4, 3, 2, 1]);
});

test("a target names what a viewer shows and has a stable key", () => {
  assert.equal(keyOf(resultTarget("model", "r1")), "result|model|r1");
  assert.equal(keyOf(fileTarget("model", "mllc-artifacts/model/a|b.md")), "file|model|mllc-artifacts/model/a|b.md");
  assert.equal(keyOf(stageTarget("deploy")), "stage|deploy|");
  assert.equal(keyOf(null), null);
});

test("choosing a stage targets its main result, or the stage itself when it has none", () => {
  const d = demo();
  d.stages.observe.results = [result("r-observe")];
  assert.deepEqual(targetForStage(d, "observe"), resultTarget("observe", "r-observe"));
  assert.deepEqual(targetForStage(d, "deploy"), stageTarget("deploy"));
});

test("at first the viewer targets the chosen stage, else the next recommended one", () => {
  const d = demo();
  d.stages.features.results = [result("r-features", { selection: "aceptado" })];
  d.stages.observe.results = [result("r-observe")];
  assert.deepEqual(initialTarget(d, null), resultTarget("features", "r-features"));
  assert.deepEqual(initialTarget(d, "observe"), resultTarget("observe", "r-observe"));
  d.state.next_recommended_stage = null;
  assert.deepEqual(initialTarget(d, null), stageTarget("intake"));
});

test("a target resolves to its result or file, or to nothing once it is gone", () => {
  const d = demo();
  d.stages.model.results = [result("r1")];
  d.stages.model.artifacts = [artifact("m/a.md")];
  assert.equal(resolveTarget(d, resultTarget("model", "r1")).result.result_id, "r1");
  assert.equal(resolveTarget(d, fileTarget("model", "m/a.md")).artifact.path, "m/a.md");
  assert.equal(resolveTarget(d, fileTarget("model", "m/a.md")).producer.result_id, "r1");
  assert.equal(resolveTarget(d, resultTarget("model", "nope")).result, null);
  assert.equal(resolveTarget(d, fileTarget("model", "nope")).artifact, null);
  assert.equal(resolveTarget(d, stageTarget("model")).stageData.summary.stage, "model");
});

test("a key reads back as the target it names, also when the path holds a |", () => {
  for (const target of [resultTarget("model", "r-1"), fileTarget("features", "mllc-artifacts/features/a|b.md"), stageTarget("deploy")]) {
    assert.deepEqual(targetOf(keyOf(target)), target);
  }
  for (const key of [null, "", "result", "result|model", "result|model|", "stage|model|x", "otro|model|r", "result|nope|r", "file|__proto__|a"]) {
    assert.equal(targetOf(key), null, String(key));
  }
});
