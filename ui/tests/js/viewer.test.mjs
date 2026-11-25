import assert from "node:assert/strict";
import { before, test } from "node:test";

import { installFakeDom } from "./fake_dom.mjs";

let viewer, model, registry, helpers;

before(async () => {
  installFakeDom();
  viewer = await import("../../src/mllc_ui/static/js/dashboard/viewer.js");
  model = await import("../../src/mllc_ui/static/js/dashboard/model.js");
  registry = await import("../../src/mllc_ui/static/js/artifact_renderers.js");
  helpers = await import("../../src/mllc_ui/static/js/helpers.js");
});

const result = (overrides = {}) => ({
  result_id: "r1", recorded_at: "2025-03-01T10:00:00Z", selection: "vigente", validity: "valido",
  depends_on: [], envelope: { conclusion: "Conclusión." }, decisions: [], rule_evaluations: [], ...overrides,
});

const file = (overrides = {}) => ({
  path: "mllc-artifacts/model/a.md", name: "a.md", label: null, extension: ".md", origin: "referenced",
  state: "found", result_id: "r1", selection: "vigente", servable: true, content_url: "api/artifact-content/model?path=a",
  size: 10, modified_at: "2025-03-01T10:00:00Z", ...overrides,
});

function data({ results = [result()], artifacts = [file()], timeline = [] } = {}) {
  return {
    phase: "ok",
    state: { stages: [{ stage: "model", status: "current" }] },
    stages: { model: { summary: { stage: "model", status: "current" }, results, artifacts, truncated: false } },
    timeline,
  };
}

/** A viewer whose markdown renderer counts its draws and its fetches. */
function counting() {
  const counts = { renders: 0, fetches: 0 };
  const reg = registry.createRendererRegistry();
  reg.register([".md"], (a, ctx) => {
    counts.renders += 1;
    const box = helpers.h("div", { class: "markdown-body" }, "Cargando…");
    ctx.fetchText(a.content_url).then((text) => box.replaceChildren(document.createTextNode(text)));
    return box;
  });
  const opened = [];
  const openedWith = [];
  const asked = [];
  const v = viewer.createViewer({
    registry: reg,
    context: { fetchText: async () => { counts.fetches += 1; return "texto"; }, fetchPreview: async () => ({}) },
    onOpen: (t, options) => { opened.push(t); openedWith.push(options); },
    onClose: () => asked.push("close"),
    onSolo: () => asked.push("solo"),
  });
  return { v, counts, opened, openedWith, asked };
}

const settle = () => new Promise((r) => setImmediate(r));
const bodyOf = (v) => v.element.find((n) => n.attributes.class?.startsWith("viewer-body"))[0];

test("an empty viewer asks to choose something from the list", () => {
  const { v } = counting();
  v.update(data());
  assert.match(v.element.textContent, /Elegí un resultado, una decisión o un archivo/);
});

test("showing a file draws its content and names it in the viewer's key", async () => {
  const { v, counts } = counting();
  v.show(model.fileTarget("model", "mllc-artifacts/model/a.md"), data());
  await settle();
  assert.equal(v.element.attributes["data-viewer-key"], "file|model|mllc-artifacts/model/a.md");
  assert.match(v.element.textContent, /texto/);
  assert.equal(counts.renders, 1);
});

test("a refresh that leaves the file unchanged keeps its content and asks for nothing", async () => {
  const { v, counts } = counting();
  const target = model.fileTarget("model", "mllc-artifacts/model/a.md");
  v.show(target, data());
  await settle();
  const before = bodyOf(v).children.slice();
  v.update(data({ timeline: [{ seq: 9, kind: "decision_recorded" }] }));
  v.show(target, data());
  await settle();
  assert.equal(counts.renders, 1);
  assert.equal(counts.fetches, 1);
  assert.deepEqual(bodyOf(v).children, before);
});

test("a refresh with a new version of the file redraws it in place", async () => {
  const { v, counts } = counting();
  v.show(model.fileTarget("model", "mllc-artifacts/model/a.md"), data());
  await settle();
  v.update(data({ artifacts: [file({ modified_at: "2025-03-01T11:00:00Z", size: 20 })] }));
  await settle();
  assert.equal(counts.renders, 2);
  assert.equal(counts.fetches, 2);
  assert.equal(v.element.attributes["data-viewer-key"], "file|model|mllc-artifacts/model/a.md");
});

test("going back to a file already read does not fetch it again", async () => {
  const { v, counts } = counting();
  const fileT = model.fileTarget("model", "mllc-artifacts/model/a.md");
  v.show(fileT, data());
  v.show(model.resultTarget("model", "r1"), data());
  v.show(fileT, data());
  await settle();
  assert.equal(counts.fetches, 1);
});

test("a refresh keeps the place the reader scrolled to", async () => {
  const { v } = counting();
  v.show(model.resultTarget("model", "r1"), data());
  bodyOf(v).scrollTop = 240;
  v.update(data({ results: [result({ decisions: [{ decision: "aceptar" }] })] }));
  await settle();
  assert.equal(bodyOf(v).scrollTop, 240);
  assert.match(v.element.textContent, /aceptar/);
});

test("showing something else starts it from the top", () => {
  const { v } = counting();
  v.show(model.resultTarget("model", "r1"), data());
  bodyOf(v).scrollTop = 240;
  v.show(model.fileTarget("model", "mllc-artifacts/model/a.md"), data());
  assert.equal(bodyOf(v).scrollTop, 0);
});

test("a result that disappears is reported without closing the viewer", () => {
  const { v } = counting();
  v.show(model.resultTarget("model", "r1"), data());
  v.update(data({ results: [] }));
  assert.match(v.element.textContent, /ya no aparece en la etapa/);
  assert.equal(v.getTarget().ref, "r1");
});

test("a stage without results says so", () => {
  const { v } = counting();
  v.show(model.stageTarget("model"), data({ results: [] }));
  assert.match(v.element.textContent, /todavía no tiene resultados/);
});

test("links inside the viewer are passed on", () => {
  const { v, opened } = counting();
  v.show(model.resultTarget("model", "r1"), data());
  const link = v.element.find((n) => n.tag === "button" && n.attributes["data-artifact-path"])[0];
  link.dispatch("click", {});
  assert.deepEqual(opened, [model.fileTarget("model", "mllc-artifacts/model/a.md")]);
});

test("Ctrl/Cmd+click on a link inside the viewer, or its abrir al lado button, opens it beside", () => {
  const { v, opened, openedWith } = counting();
  v.show(model.resultTarget("model", "r1"), data());
  const chip = v.element.find((n) => n.tag === "button" && n.attributes["data-artifact-path"])[0];
  chip.dispatch("click", { ctrlKey: true });
  chip.dispatch("click", { metaKey: true });
  chip.dispatch("click", {});
  const beside = v.element.find((n) => n.tag === "button" && n.attributes.class === "open-side");
  assert.ok(beside.length >= 1);
  assert.match(beside[0].attributes["aria-label"], /Abrir al lado/);
  beside[0].dispatch("click", {});
  assert.deepEqual(openedWith.map((o) => o?.side), [true, true, false, true]);
  assert.equal(opened.length, 4);
});

test("the producer link of a file opens beside too", () => {
  const { v, opened, openedWith } = counting();
  v.show(model.fileTarget("model", "mllc-artifacts/model/a.md"), data());
  const link = v.element.find((n) => n.tag === "button" && n.attributes.class === "link")[0];
  link.dispatch("click", { ctrlKey: true });
  assert.deepEqual(opened, [model.resultTarget("model", "r1")]);
  assert.equal(openedWith[0].side, true);
  assert.ok(v.element.find((n) => n.attributes.class === "open-side").length >= 1);
});

test("the viewer's close and solo buttons say what was asked", () => {
  const { v, asked } = counting();
  v.show(model.resultTarget("model", "r1"), data());
  const control = (action) => v.element.find((n) => n.attributes["data-viewer-action"] === action)[0];
  assert.match(control("close").attributes["aria-label"], /Cerrar/);
  assert.match(control("solo").attributes["aria-label"], /solo/);
  control("solo").dispatch("click", {});
  control("close").dispatch("click", {});
  assert.deepEqual(asked, ["solo", "close"]);
});

test("a viewer takes its place in the grid, the focused one marked, and a folded one keeps its scroll", () => {
  const { v } = counting();
  v.show(model.resultTarget("model", "r1"), data());
  v.place(0, { focused: true, canSolo: true });
  assert.equal(v.element.attributes["data-slot"], "0");
  assert.equal(v.element.style.order, "0");
  assert.match(v.element.attributes.class, /viewer-focused/);
  assert.equal(v.element.hidden, false);
  bodyOf(v).scrollTop = 240;
  v.place(-1, { focused: false, canSolo: true });
  assert.equal(v.element.hidden, true);
  assert.doesNotMatch(v.element.attributes.class, /viewer-focused/);
  bodyOf(v).scrollTop = 0; // a hidden box forgets its scroll
  v.update(data({ results: [result({ decisions: [{ decision: "aceptar" }] })] }));
  v.place(1, { focused: false, canSolo: false });
  assert.equal(v.element.hidden, false);
  assert.equal(bodyOf(v).scrollTop, 240);
  assert.match(v.element.textContent, /aceptar/);
  const solo = v.element.find((n) => n.attributes["data-viewer-action"] === "solo")[0];
  assert.equal(solo.disabled, true);
});
