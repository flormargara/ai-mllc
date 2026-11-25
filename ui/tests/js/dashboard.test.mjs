import assert from "node:assert/strict";
import { before, test } from "node:test";

import { installFakeDom } from "./fake_dom.mjs";

let dashboard, selectionModule, registry, helpers;

before(async () => {
  installFakeDom();
  dashboard = await import("../../src/mllc_ui/static/js/dashboard/dashboard.js");
  selectionModule = await import("../../src/mllc_ui/static/js/selection.js");
  registry = await import("../../src/mllc_ui/static/js/artifact_renderers.js");
  helpers = await import("../../src/mllc_ui/static/js/helpers.js");
});

const STAGES = ["intake", "understand", "observe", "features", "dataset", "model", "deploy"];
const STATUS = {
  intake: "current", understand: "current", observe: "current",
  features: "needs_review", dataset: "off_path", model: "needs_review", deploy: "exploring",
};

const resultOf = (stage, overrides = {}) => ({
  result_id: `r-${stage}`, recorded_at: "2025-03-01T10:00:00Z",
  selection: STATUS[stage] === "current" ? "vigente" : "aceptado",
  validity: STATUS[stage] === "needs_review" ? "requiere_revision" : "valido",
  depends_on: [], envelope: { conclusion: `Conclusión de ${stage}.` }, decisions: [], rule_evaluations: [], ...overrides,
});

const ARTIFACTS = {
  model: [{
    path: "mllc-artifacts/model/notas.md", name: "notas.md", label: null, extension: ".md", origin: "unreferenced",
    state: "found", result_id: null, servable: true, content_url: "api/artifact-content/model?path=n", size: 5, modified_at: "t1",
  }],
  intake: [{
    path: "mllc-artifacts/intake/brief.md", name: "brief.md", label: null, extension: ".md", origin: "referenced",
    state: "found", result_id: "r-intake", servable: true, content_url: "api/artifact-content/intake?path=b", size: 5, modified_at: "t1",
  }],
};

function demoData(overrides = {}) {
  const state = {
    initiative_id: "initiative_x",
    fingerprint: "1",
    stages: STAGES.map((stage) => ({
      stage, status: STATUS[stage], on_path: STATUS[stage] === "current", is_next: stage === "features",
      result_count: stage === "deploy" ? 0 : 1, current_result_id: STATUS[stage] === "current" ? `r-${stage}` : null,
    })),
    next_recommended_stage: "features",
    blockers: [{ result_id: "r-features", stage: "features" }, { result_id: "r-model", stage: "model" }],
  };
  const stages = Object.fromEntries(STAGES.map((stage) => [stage, {
    summary: state.stages.find((s) => s.stage === stage),
    results: stage === "deploy" ? [] : [resultOf(stage)],
    artifacts: ARTIFACTS[stage] ?? [],
    truncated: false,
  }]));
  const timeline = [
    { seq: 1, kind: "initiative_created", stage: null, recorded_at: "2025-03-01T09:00:00Z" },
    { seq: 2, kind: "result_recorded", stage: "intake", result_id: "r-intake", conclusion: "Conclusión de intake.", recorded_at: "2025-03-01T10:00:00Z" },
  ];
  return { phase: "ok", state, stages, timeline, connected: true, error: null, ...overrides };
}

function fakeData(initial) {
  let view = initial;
  const listeners = new Set();
  return {
    get: () => view,
    subscribe(fn) { listeners.add(fn); fn(view); return () => listeners.delete(fn); },
    set(next) { view = next; for (const fn of [...listeners]) fn(view); },
  };
}

/** A window `width` pixels wide that can be resized. */
function fakeWindow(width) {
  const listeners = [];
  return {
    innerWidth: width,
    addEventListener(type, fn) { if (type === "resize") listeners.push(fn); },
    resize(next) { this.innerWidth = next; for (const fn of listeners) fn(); },
  };
}

function mount({ data = fakeData(demoData()), selection = selectionModule.createSelection(), win = fakeWindow(1800) } = {}) {
  const root = helpers.h("div");
  const fetched = [];
  const reg = registry.createRendererRegistry();
  reg.register([".md"], (a, ctx) => { ctx.fetchText(a.content_url); return helpers.h("p", {}, `contenido de ${a.name}`); });
  dashboard.mountDashboard(root, {
    data,
    selection,
    viewer: { registry: reg, context: { fetchText: async (url) => { fetched.push(url); return ""; } } },
    win,
  });
  const allViewers = () => root.find((n) => /^panel viewer(\s|$)/.test(n.attributes.class ?? ""));
  /** The visible viewers, in grid order. */
  const shown = () => allViewers().filter((n) => n.hidden !== true)
    .sort((a, b) => Number(a.attributes["data-slot"]) - Number(b.attributes["data-slot"]));
  const keys = (nodes) => nodes.map((n) => n.attributes["data-viewer-key"]);
  /** The focused viewer. */
  const viewer = () => allViewers().find((n) => /viewer-focused/.test(n.attributes.class));
  const bar = () => root.find((n) => n.attributes.class === "viewer-bar")[0];
  const tabs = () => bar().find((n) => n.attributes.class === "viewer-tab");
  const grid = () => root.find((n) => /^viewer-grid\b/.test(n.attributes.class ?? ""))[0];
  const shell = () => root.find((n) => /^shell\b/.test(n.attributes.class ?? ""))[0];
  const list = () => root.find((n) => n.attributes.class === "panel list")[0];
  const side = () => root.find((n) => n.attributes.class === "panel sidebar")[0];
  const button = (where, predicate) => where().find((n) => n.tag === "button" && predicate(n))[0];
  const beside = (where, predicate) => where().find((n) => n.attributes.class?.includes("open-side") && predicate(n))[0];
  return { root, data, selection, win, viewer, allViewers, shown, keys, bar, tabs, grid, shell, list, side, button, beside, fetched };
}

test("before the data arrives the page says it is loading", () => {
  const { root } = mount({ data: fakeData({ phase: "loading", stages: {}, timeline: [] }) });
  assert.match(root.textContent, /Cargando/);
});

test("at first the list shows Historia and the viewer the next stage's main result", () => {
  const { list, viewer } = mount();
  assert.match(list().textContent, /Historia/);
  assert.equal(viewer().attributes["data-viewer-key"], "result|features|r-features");
  assert.match(viewer().textContent, /Conclusión de features\./);
});

test("choosing a stage lists it and opens its current result", () => {
  const { list, viewer, side, button, selection } = mount();
  button(side, (n) => n.attributes["data-focus-key"] === "stage:observe").dispatch("click", {});
  assert.equal(selection.get(), "observe");
  assert.match(list().textContent, /3\. Observe/);
  assert.equal(viewer().attributes["data-viewer-key"], "result|observe|r-observe");
});

test("a stage chosen before the data arrives (a shared link) is shown with its current result", () => {
  const data = fakeData({ phase: "loading", stages: {}, timeline: [] });
  const selection = selectionModule.createSelection();
  selection.select("observe");
  const { list, viewer } = mount({ data, selection });
  data.set(demoData());
  assert.match(list().textContent, /Observe/);
  assert.equal(viewer().attributes["data-viewer-key"], "result|observe|r-observe");
});

test("choosing Historia keeps what the viewer shows", () => {
  const { list, viewer, side, button, selection } = mount();
  button(side, (n) => n.attributes["data-focus-key"] === "stage:model").dispatch("click", {});
  button(side, (n) => n.attributes["data-history"] !== undefined).dispatch("click", {});
  assert.equal(selection.get(), null);
  assert.match(list().textContent, /Historia/);
  assert.equal(viewer().attributes["data-viewer-key"], "result|model|r-model");
});

test("a click in the list replaces what the viewer shows", () => {
  const { list, viewer, side, button } = mount();
  button(side, (n) => n.attributes["data-focus-key"] === "stage:model").dispatch("click", {});
  button(list, (n) => /notas\.md/.test(n.textContent)).dispatch("click", {});
  assert.equal(viewer().attributes["data-viewer-key"], "file|model|mllc-artifacts/model/notas.md");
  assert.match(viewer().textContent, /sin referenciar/);
  assert.match(viewer().textContent, /contenido de notas\.md/);
});

test("the next-stage KPI and a blocker open that stage or the blocked result", () => {
  const { root, viewer, selection } = mount();
  const kpi = (name) => root.find((n) => n.attributes["data-kpi"] === name)[0];
  kpi("blockers").find((n) => n.tag === "button")[1].dispatch("click", {});
  assert.equal(selection.get(), "model");
  assert.equal(viewer().attributes["data-viewer-key"], "result|model|r-model");
  kpi("next").dispatch("click", {});
  assert.equal(selection.get(), "features");
  assert.equal(viewer().attributes["data-viewer-key"], "result|features|r-features");
});

test("a stage with no result opens the stage itself", () => {
  const { viewer, side, button } = mount();
  button(side, (n) => n.attributes["data-focus-key"] === "stage:deploy").dispatch("click", {});
  assert.equal(viewer().attributes["data-viewer-key"], "stage|deploy|");
  assert.match(viewer().textContent, /todavía no tiene resultados/);
});

test("a live refresh keeps the viewer on what it showed and does not fetch an unchanged file again", async () => {
  const { data, list, viewer, side, button, fetched } = mount();
  button(side, (n) => n.attributes["data-focus-key"] === "stage:model").dispatch("click", {});
  button(list, (n) => /notas\.md/.test(n.textContent)).dispatch("click", {});
  const next = demoData();
  next.timeline = [...next.timeline, { seq: 3, kind: "decision_recorded", stage: "intake", result_id: "r-intake", decision: "aceptar" }];
  next.state = { ...next.state, fingerprint: "2" };
  data.set(next);
  await new Promise((r) => setImmediate(r));
  assert.equal(viewer().attributes["data-viewer-key"], "file|model|mllc-artifacts/model/notas.md");
  assert.equal(fetched.length, 1);
  const changed = demoData();
  changed.stages.model.artifacts[0].modified_at = "t2";
  data.set(changed);
  await new Promise((r) => setImmediate(r));
  assert.equal(fetched.length, 2);
});

test("losing the connection keeps the dashboard and says so", () => {
  const { data, root, viewer } = mount();
  data.set({ ...demoData(), connected: false });
  assert.match(root.textContent, /Sin conexión/);
  assert.equal(viewer().attributes["data-viewer-key"], "result|features|r-features");
});

test("a state that can no longer be read is reported, choosing a stage meanwhile does not break, and it comes back", () => {
  const { data, root, selection, viewer } = mount();
  data.set({ phase: "error", state: null, stages: {}, timeline: [], connected: true, error: "El journal está dañado." });
  assert.match(root.textContent, /No se pudo leer el estado/);
  assert.match(root.textContent, /El journal está dañado\./);
  assert.doesNotThrow(() => selection.select("observe"));
  data.set(demoData());
  assert.match(root.textContent, /Observe/);
  assert.equal(viewer().attributes["data-viewer-key"], "result|observe|r-observe");
});

/** Ctrl+click `stage` in the sidebar: chooses it and opens its main result beside. */
const besideStage = (side, stage) =>
  side().find((n) => n.tag === "button" && n.attributes["data-focus-key"] === `stage:${stage}`)[0].dispatch("click", { ctrlKey: true });

test("at 1800px four viewers opened beside leave three visible, one big and two stacked, and one tab", () => {
  const { shown, keys, tabs, grid, bar, side, allViewers } = mount();
  for (const stage of ["intake", "understand", "observe"]) besideStage(side, stage);
  assert.equal(allViewers().length, 4);
  assert.deepEqual(keys(shown()), ["result|intake|r-intake", "result|understand|r-understand", "result|observe|r-observe"]);
  assert.equal(grid().attributes.class, "viewer-grid viewer-grid-n3");
  assert.equal(tabs().length, 1);
  assert.match(tabs()[0].textContent, /Features/);
  assert.match(bar().textContent, /3\/3/);
  assert.match(bar().textContent, /Ctrl\/Cmd\+clic o ⧉ abre al lado/);
});

test("at 1300px two viewers fit and at 1000px one; resizing folds and unfolds without closing any", () => {
  const { win, shown, allViewers, tabs, bar, side, shell, list } = mount({ win: fakeWindow(1300) });
  besideStage(side, "intake");
  besideStage(side, "observe");
  assert.equal(shown().length, 2);
  assert.equal(tabs().length, 1);
  assert.match(bar().textContent, /2\/2/);
  assert.doesNotMatch(shell().attributes.class, /shell-narrow/);
  win.resize(1000);
  assert.equal(shown().length, 1);
  assert.equal(tabs().length, 2);
  assert.equal(allViewers().length, 3);
  assert.match(bar().textContent, /1\/1/);
  assert.match(shell().attributes.class, /shell-narrow/);
  win.resize(1800);
  assert.equal(shown().length, 3);
  assert.equal(tabs().length, 0);
  assert.equal(allViewers().length, 3);
  assert.doesNotMatch(shell().attributes.class, /shell-narrow/);
  assert.ok(list());
});

test("below 1100px the list hides behind Mostrar lista", () => {
  const { bar, shell } = mount({ win: fakeWindow(1000) });
  const toggle = () => bar().find((n) => n.attributes["data-list-toggle"] !== undefined)[0];
  assert.match(toggle().textContent, /Mostrar lista/);
  assert.equal(toggle().attributes["aria-expanded"], "false");
  assert.doesNotMatch(shell().attributes.class, /list-open/);
  toggle().dispatch("click", {});
  assert.match(shell().attributes.class, /shell-narrow list-open/);
  assert.match(toggle().textContent, /Ocultar lista/);
  assert.equal(toggle().attributes["aria-expanded"], "true");
  toggle().dispatch("click", {});
  assert.doesNotMatch(shell().attributes.class, /list-open/);
});

test("a tab takes the focused viewer's place, close shuts a viewer and solo leaves it alone", () => {
  const { shown, keys, tabs, viewer, side, allViewers } = mount({ win: fakeWindow(1300) });
  besideStage(side, "intake");
  besideStage(side, "observe"); // visible intake observe, tab features
  assert.deepEqual(keys(shown()), ["result|intake|r-intake", "result|observe|r-observe"]);
  tabs()[0].find((n) => n.attributes.class === "viewer-tab-main")[0].dispatch("click", {});
  assert.deepEqual(keys(shown()), ["result|intake|r-intake", "result|features|r-features"]);
  assert.equal(viewer().attributes["data-viewer-key"], "result|features|r-features");
  assert.match(tabs()[0].textContent, /Observe/);
  const control = (node, action) => node.find((n) => n.attributes["data-viewer-action"] === action)[0];
  control(shown()[0], "solo").dispatch("click", {});
  assert.deepEqual(keys(shown()), ["result|intake|r-intake"]);
  assert.equal(tabs().length, 2);
  assert.equal(allViewers().length, 3);
  control(shown()[0], "close").dispatch("click", {});
  assert.equal(allViewers().length, 2);
  assert.deepEqual(keys(shown()).sort(), ["result|features|r-features", "result|observe|r-observe"]);
  tabs().length === 0 || assert.fail("no tab should be left");
});

test("closing a tab closes its viewer", () => {
  const { tabs, side, allViewers } = mount({ win: fakeWindow(1000) });
  besideStage(side, "intake");
  assert.equal(tabs().length, 1);
  tabs()[0].find((n) => n.attributes.class === "viewer-tab-close")[0].dispatch("click", {});
  assert.equal(tabs().length, 0);
  assert.equal(allViewers().length, 1);
});

test("Ctrl/Cmd+click in the list, the sidebar and a viewer's links opens beside", () => {
  const { shown, keys, list, side, button, beside } = mount();
  button(side, (n) => n.attributes["data-focus-key"] === "stage:intake").dispatch("click", { ctrlKey: true });
  assert.deepEqual(keys(shown()), ["result|features|r-features", "result|intake|r-intake"]);
  button(list, (n) => n.attributes["data-focus-key"] === "item:result|intake|r-intake").dispatch("click", { metaKey: true });
  assert.equal(shown().length, 2); // already visible: only the focus moves
  const chip = shown()[1].find((n) => n.attributes["data-artifact-path"] === "mllc-artifacts/intake/brief.md")[0];
  chip.dispatch("click", { ctrlKey: true });
  assert.deepEqual(keys(shown()), ["result|features|r-features", "result|intake|r-intake", "file|intake|mllc-artifacts/intake/brief.md"]);
  beside(list, (n) => /brief\.md/.test(n.attributes["aria-label"])).dispatch("click", {});
  assert.equal(shown().length, 3);
});

test("the sidebar opens beside only with Ctrl/Cmd+click: its stages carry no ⧉ button", () => {
  const { side, beside } = mount();
  assert.equal(beside(side, () => true), undefined);
  assert.doesNotMatch(side().textContent, /⧉/);
});

test("a plain click on a list row replaces the focused viewer; the list marks the focused and the open ones", () => {
  const { shown, keys, list, side, button } = mount();
  besideStage(side, "intake");
  button(side, (n) => n.attributes["data-focus-key"] === "stage:intake").dispatch("click", {});
  button(list, (n) => /brief\.md/.test(n.textContent)).dispatch("click", {});
  assert.deepEqual(keys(shown()), ["result|features|r-features", "file|intake|mllc-artifacts/intake/brief.md"]);
  const row = (key) => list().find((n) => n.tag === "li" && n.find((b) => b.attributes["data-focus-key"] === `item:${key}`).length)[0];
  assert.match(row("file|intake|mllc-artifacts/intake/brief.md").attributes.class, /item-active/);
  assert.doesNotMatch(row("result|intake|r-intake").attributes.class, /item-active|item-open/);
});

test("pointing at a viewer gives it the focus", () => {
  const { shown, viewer, side } = mount();
  besideStage(side, "intake");
  assert.equal(viewer().attributes["data-viewer-key"], "result|intake|r-intake");
  shown()[0].dispatch("pointerdown", {});
  assert.equal(viewer().attributes["data-viewer-key"], "result|features|r-features");
});

test("a live refresh keeps every viewer, folded ones too, with their content and scroll", async () => {
  const { data, shown, allViewers, keys, side, tabs } = mount({ win: fakeWindow(1300) });
  besideStage(side, "intake");
  besideStage(side, "observe");
  const before = keys(allViewers()).sort();
  const body = (node) => node.find((n) => n.attributes.class?.startsWith("viewer-body"))[0];
  body(shown()[0]).scrollTop = 120;
  const next = demoData();
  next.stages.features.results[0].decisions = [{ decision: "aceptar", decided_by: "ds", recorded_at: "2025-03-02T10:00:00Z" }];
  next.state = { ...next.state, fingerprint: "2" };
  data.set(next);
  await new Promise((r) => setImmediate(r));
  assert.deepEqual(keys(allViewers()).sort(), before);
  assert.equal(tabs().length, 1);
  assert.equal(body(shown()[0]).scrollTop, 120);
  const folded = allViewers().find((n) => n.hidden === true);
  assert.equal(folded.attributes["data-viewer-key"], "result|features|r-features");
  assert.match(folded.textContent, /aceptar/);
});

const BRIEF = "file|intake|mllc-artifacts/intake/brief.md";

test("a link with a stage, viewers, a tab and the focus brings them all back", () => {
  const data = fakeData({ phase: "loading", stages: {}, timeline: [] });
  const selection = selectionModule.createSelection();
  selection.restore("model", { visible: ["result|intake|r-intake", BRIEF], folded: ["result|observe|r-observe"], focus: BRIEF });
  const { list, shown, keys, viewer, tabs } = mount({ data, selection });
  data.set(demoData());
  assert.equal(selection.get(), "model");
  assert.match(list().textContent, /6\. Model/);
  assert.deepEqual(keys(shown()), ["result|intake|r-intake", BRIEF]);
  assert.equal(viewer().attributes["data-viewer-key"], BRIEF);
  assert.equal(tabs().length, 1);
  assert.match(tabs()[0].textContent, /Observe/);
});

test("the selection learns which viewers are open, which are tabs and which has the focus", () => {
  const { selection, side, shown } = mount({ win: fakeWindow(1300) });
  assert.deepEqual(selection.viewers(), { visible: ["result|features|r-features"], folded: [], focus: "result|features|r-features" });
  besideStage(side, "intake");
  besideStage(side, "observe");
  shown()[0].dispatch("pointerdown", {});
  assert.deepEqual(selection.viewers(), {
    visible: ["result|intake|r-intake", "result|observe|r-observe"],
    folded: ["result|features|r-features"],
    focus: "result|intake|r-intake",
  });
});

test("a link naming a result or a file that is gone says so in those viewers, and the rest works", () => {
  const selection = selectionModule.createSelection();
  selection.restore("model", {
    visible: ["result|model|r-borrado", "file|model|mllc-artifacts/model/borrado.md", "result|intake|r-intake"],
    folded: [],
    focus: "result|intake|r-intake",
  });
  const { shown, viewer, list, button } = mount({ selection });
  assert.match(shown()[0].textContent, /ya no aparece en la etapa/);
  assert.match(shown()[1].textContent, /ya no está en la lista de la etapa/);
  assert.match(viewer().textContent, /Conclusión de intake\./);
  button(list, (n) => /notas\.md/.test(n.textContent)).dispatch("click", {});
  assert.equal(viewer().attributes["data-viewer-key"], "file|model|mllc-artifacts/model/notas.md");
});

test("a link with more viewers than fit keeps the focused one visible and folds the rest", () => {
  const selection = selectionModule.createSelection();
  selection.restore(null, { visible: ["result|intake|r-intake", "result|observe|r-observe"], folded: [], focus: "result|observe|r-observe" });
  const { shown, keys, tabs, list } = mount({ selection, win: fakeWindow(1000) });
  assert.match(list().textContent, /Historia/);
  assert.deepEqual(keys(shown()), ["result|observe|r-observe"]);
  assert.equal(tabs().length, 1);
  assert.deepEqual(selection.viewers().folded, ["result|intake|r-intake"]);
});

test("a new link in the same page brings back its viewers instead of opening the stage's result", () => {
  const { selection, shown, keys, viewer, list } = mount();
  selection.restore("intake", { visible: [BRIEF, "result|model|r-model"], folded: [], focus: "result|model|r-model" });
  assert.match(list().textContent, /1\. Intake/);
  assert.deepEqual(keys(shown()), [BRIEF, "result|model|r-model"]);
  assert.equal(viewer().attributes["data-viewer-key"], "result|model|r-model");
  selection.restore("intake", { visible: ["result|observe|r-observe"], folded: [], focus: "result|observe|r-observe" });
  assert.deepEqual(keys(shown()), ["result|observe|r-observe"]);
});
