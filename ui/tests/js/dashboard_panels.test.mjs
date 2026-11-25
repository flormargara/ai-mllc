import assert from "node:assert/strict";
import { before, test } from "node:test";

import { container, installFakeDom } from "./fake_dom.mjs";

let sidebar, kpis, topbar, status;

before(async () => {
  installFakeDom();
  sidebar = await import("../../src/mllc_ui/static/js/dashboard/sidebar.js");
  kpis = await import("../../src/mllc_ui/static/js/dashboard/kpis.js");
  topbar = await import("../../src/mllc_ui/static/js/dashboard/topbar.js");
  status = await import("../../src/mllc_ui/static/js/dashboard/status.js");
});

const STAGES = ["intake", "understand", "observe", "features", "dataset", "model", "deploy"];
const STATUS = {
  intake: "current", understand: "current", observe: "current",
  features: "needs_review", dataset: "off_path", model: "needs_review", deploy: "exploring",
};
const COUNTS = { intake: 1, understand: 1, observe: 1, features: 1, dataset: 2, model: 1, deploy: 1 };

function demo(overrides = {}) {
  const state = {
    initiative_id: "initiative_e1306be86892",
    stages: STAGES.map((stage) => ({
      stage, status: STATUS[stage], on_path: STATUS[stage] === "current", is_next: stage === "features",
      result_count: COUNTS[stage], current_result_id: STATUS[stage] === "current" ? `r-${stage}` : null,
    })),
    next_recommended_stage: "features",
    blockers: [{ result_id: "result_features01", stage: "features" }, { result_id: "result_model0001", stage: "model" }],
    ...overrides,
  };
  const timeline = [
    { seq: 1, kind: "initiative_created", stage: null },
    ...Array.from({ length: 8 }, (_, i) => ({ seq: i + 2, kind: "decision_recorded", stage: i === 7 ? "model" : "intake", decision: i === 7 ? "seleccionar" : "aceptar" })),
  ];
  return { phase: "ok", state, stages: {}, timeline, connected: true, error: null };
}

// -- sidebar -----------------------------------------------------------------

test("the sidebar shows the seven stages in order with their status and result count", () => {
  const root = container(sidebar.renderSidebar(demo(), { selected: null }));
  const steps = root.find((n) => n.tag === "li" && "data-stage" in n.attributes);
  assert.deepEqual(steps.map((n) => n.attributes["data-stage"]), STAGES);
  assert.match(steps[0].attributes.class, /tone-current/);
  assert.match(steps[3].attributes.class, /tone-needs_review/);
  assert.match(steps[4].textContent, /Dataset/);
  assert.match(steps[4].textContent, /Fuera del camino/);
  assert.match(steps[4].textContent, /\b2\b/);
  assert.match(steps[6].textContent, /En exploración/);
  assert.match(steps[0].textContent, /Vigente/);
});

test("the sidebar marks the next recommended stage, and only that one", () => {
  const root = container(sidebar.renderSidebar(demo(), { selected: null }));
  const marked = root.find((n) => n.attributes.class === "step-next");
  assert.equal(marked.length, 1);
  assert.match(marked[0].textContent, /siguiente/);
  const step = root.find((n) => n.tag === "li" && n.attributes["data-stage"] === "features")[0];
  assert.match(step.textContent, /siguiente/);
});

test("the sidebar ends with Historia, chosen when no stage is", () => {
  const opened = [];
  const root = container(sidebar.renderSidebar(demo(), { selected: null, onHistory: () => opened.push("historia") }));
  const history = root.find((n) => n.tag === "button" && n.attributes["data-history"] !== undefined)[0];
  assert.match(history.textContent, /Historia/);
  assert.match(history.textContent, /9/);
  assert.equal(history.attributes["aria-current"], "true");
  history.dispatch("click", {});
  assert.deepEqual(opened, ["historia"]);
});

test("choosing a stage in the sidebar reports it, and the chosen stage is marked", () => {
  const chosen = [];
  const root = container(sidebar.renderSidebar(demo(), { selected: "model", onStage: (s) => chosen.push(s) }));
  const buttons = root.find((n) => n.tag === "button" && "data-focus-key" in n.attributes && n.attributes["data-history"] === undefined);
  assert.equal(buttons.length, 7);
  assert.deepEqual(buttons.filter((b) => b.attributes["aria-current"] === "true").map((b) => b.attributes["data-focus-key"]), ["stage:model"]);
  buttons[3].dispatch("click", {});
  assert.deepEqual(chosen, ["features"]);
  const history = root.find((n) => n.attributes["data-history"] !== undefined)[0];
  assert.equal(history.attributes["aria-current"], undefined);
});

// -- KPIs --------------------------------------------------------------------

test("the KPIs match the demo: next Features, 8 results, 8 decisions and 2 blockers", () => {
  const root = container(kpis.renderKpis(demo()));
  const value = (name) => root.find((n) => n.attributes["data-kpi"] === name)[0];
  assert.match(value("next").textContent, /Features/);
  assert.match(value("next").textContent, /3 de 7/);
  assert.match(value("results").textContent, /\b8\b/);
  assert.match(value("results").textContent, /3 vigentes/);
  assert.match(value("decisions").textContent, /\b8\b/);
  assert.match(value("decisions").textContent, /seleccionar/);
  assert.match(value("decisions").textContent, /Model/);
  assert.match(value("blockers").textContent, /\b2\b/);
  assert.match(value("blockers").textContent, /Features/);
  assert.match(value("blockers").textContent, /Model/);
});

test("the next stage's bar shows how much of the path is done", () => {
  const root = container(kpis.renderKpis(demo()));
  const fill = root.find((n) => n.attributes.class === "bar-fill")[0];
  assert.equal(fill.style.width, "43%");
});

test("the next stage opens that stage, and each blocker opens its result", () => {
  const stages = [];
  const blockers = [];
  const root = container(kpis.renderKpis(demo(), { onStage: (s) => stages.push(s), onBlocker: (b) => blockers.push(b) }));
  root.find((n) => n.attributes["data-kpi"] === "next")[0].dispatch("click", {});
  assert.deepEqual(stages, ["features"]);
  const blockerButtons = root.find((n) => n.tag === "button" && "data-blocker" in n.attributes);
  assert.equal(blockerButtons.length, 2);
  blockerButtons[1].dispatch("click", {});
  assert.deepEqual(blockers, [{ result_id: "result_model0001", stage: "model" }]);
});

test("with nothing next and nothing blocked the KPIs say so and offer no action", () => {
  const root = container(kpis.renderKpis(demo({ next_recommended_stage: null, blockers: [] })));
  assert.match(root.textContent, /Ninguna/);
  assert.match(root.textContent, /nada que revisar/);
  assert.equal(root.find((n) => n.tag === "button").length, 0);
});

// -- top bar -----------------------------------------------------------------

test("the top bar shows the initiative, the current path and that the panel is live", () => {
  const text = container(topbar.renderTopbar(demo())).textContent;
  assert.match(text, /Panel de seguimiento/);
  assert.match(text, /initiative_e1306be86892/);
  assert.match(text, /Intake → Understand → Observe/);
  assert.match(text, /En vivo/);
});

test("the top bar says when the panel lost its connection", () => {
  const text = container(topbar.renderTopbar({ ...demo(), connected: false })).textContent;
  assert.match(text, /Sin conexión/);
  assert.doesNotMatch(text, /En vivo/);
});

test("the top bar says when the path is still empty", () => {
  const d = demo();
  d.state.stages = d.state.stages.map((s) => ({ ...s, on_path: false }));
  assert.match(container(topbar.renderTopbar(d)).textContent, /Sin camino vigente/);
});

// -- loading, empty and error states -------------------------------------------

test("without an initiative the page shows a friendly empty state", () => {
  const text = container(status.renderStatus({ phase: "empty" })).textContent;
  assert.match(text, /Todavía no hay una iniciativa/);
  assert.doesNotMatch(text, /Error|Traceback|undefined/);
});

test("loading and a read failure are reported in plain language", () => {
  assert.match(container(status.renderStatus({ phase: "loading" })).textContent, /Cargando/);
  const failed = container(status.renderStatus({ phase: "error", error: "Sin red." })).textContent;
  assert.match(failed, /No se pudo leer el estado/);
  assert.match(failed, /Sin red\./);
  assert.match(failed, /volverá a intentar/);
});

test("text from the state is never interpreted as markup", () => {
  const hostile = demo({
    initiative_id: "<img src=x onerror=alert(1)>",
    blockers: [{ result_id: "<img src=x onerror=alert(1)>", stage: "features" }],
  });
  const root = container([
    ...topbar.renderTopbar(hostile), ...sidebar.renderSidebar(hostile, {}), ...kpis.renderKpis(hostile),
  ]);
  assert.equal(root.find((n) => n.tag === "img").length, 0);
});
