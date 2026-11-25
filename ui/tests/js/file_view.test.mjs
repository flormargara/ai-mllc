import assert from "node:assert/strict";
import { before, test } from "node:test";

import { container, installFakeDom } from "./fake_dom.mjs";

let view, model, registry, helpers;

before(async () => {
  installFakeDom();
  registry = await import("../../src/mllc_ui/static/js/artifact_renderers.js");
  view = await import("../../src/mllc_ui/static/js/dashboard/file_view.js");
  model = await import("../../src/mllc_ui/static/js/dashboard/model.js");
  helpers = await import("../../src/mllc_ui/static/js/helpers.js");
});

function artifact(overrides = {}) {
  return {
    path: "mllc-artifacts/intake/brief.md",
    name: "brief.md",
    label: null,
    extension: ".md",
    origin: "referenced",
    state: "found",
    result_id: "result_aaaaaaaaaaaa",
    selection: "vigente",
    servable: true,
    content_url: "api/artifact-content/intake?path=x",
    size: 120,
    modified_at: "2025-03-01T10:00:00+00:00",
    ...overrides,
  };
}

const producer = { result_id: "result_aaaaaaaaaaaa", selection: "vigente", validity: "valido" };

/** The viewer content for `file` in the intake stage; `options` go to `fileView`. */
function content(file, options = {}, results = [producer]) {
  const stageData = { summary: { stage: "intake" }, results, artifacts: file ? [file] : [] };
  const resolved = model.resolveTarget({ stages: { intake: stageData } }, model.fileTarget("intake", file?.path ?? "gone.md"));
  return view.fileView(resolved, options);
}

const head = (c) => container([helpers.h("span", {}, c.title), c.sub, c.aside].flat().filter(Boolean));
const body = (c) => container([c.body()].flat());

function markdownRegistry(render) {
  const reg = registry.createRendererRegistry();
  reg.register([".md"], render);
  return reg;
}

test("the header shows the path and the result that produced the file", () => {
  const opened = [];
  const c = content(artifact({ label: "Brief del proyecto" }), { onOpen: (t) => opened.push(t) });
  const text = head(c).textContent;
  assert.match(text, /Brief del proyecto/);
  assert.match(text, /mllc-artifacts\/intake\/brief\.md/);
  assert.match(text, /Lo produjo/);
  assert.match(text, /Intake/);
  assert.match(text, /result_aaaaa…/);
  assert.match(text, /Vigente/);
  const link = head(c).find((n) => n.tag === "button")[0];
  link.dispatch("click", {});
  assert.deepEqual(opened, [model.resultTarget("intake", "result_aaaaaaaaaaaa")]);
});

test("the header of a file no result references says 'sin referenciar'", () => {
  const text = head(content(artifact({ origin: "unreferenced", result_id: null, selection: null }))).textContent;
  assert.match(text, /sin referenciar/);
  assert.doesNotMatch(text, /Lo produjo/);
});

test("a file is titled by its label, else by its name, and its size and date are given", () => {
  assert.match(head(content(artifact())).textContent, /brief\.md/);
  assert.match(head(content(artifact())).textContent, /120 B/);
});

test("the body says it shows the current content on disk", () => {
  const c = content(artifact(), { registry: markdownRegistry(() => helpers.h("p", {}, "contenido")) });
  assert.match(body(c).textContent, /contenido actual en disco/);
  assert.match(body(c).textContent, /no el del momento/);
});

test("a servable file is drawn by its renderer, with both ways of reading content", () => {
  const calls = [];
  const reg = markdownRegistry((a, ctx) => {
    calls.push([a.path, typeof ctx.fetchText, typeof ctx.fetchPreview]);
    return helpers.h("p", { class: "custom" }, `contenido de ${a.name}`);
  });
  const root = body(content(artifact(), { registry: reg }));
  assert.match(root.textContent, /contenido de brief\.md/);
  assert.deepEqual(calls, [["mllc-artifacts/intake/brief.md", "function", "function"]]);
});

test("a type with no renderer, like a notebook, shows only its name and path", () => {
  const notebook = artifact({ path: "mllc-artifacts/intake/x.ipynb", name: "x.ipynb", extension: ".ipynb", servable: false, content_url: null });
  const text = body(content(notebook, { registry: registry.createRendererRegistry() })).textContent;
  assert.match(text, /mllc-artifacts\/intake\/x\.ipynb/);
  assert.match(text, /Solo se muestran el nombre y la ruta/);
});

test("a missing file is marked and nothing is rendered", () => {
  const calls = [];
  const reg = markdownRegistry(() => { calls.push(1); return null; });
  const c = content(artifact({ state: "missing", servable: false, content_url: null, size: null, modified_at: null }), { registry: reg });
  assert.match(head(c).textContent, /archivo no encontrado/);
  assert.match(body(c).textContent, /archivo no encontrado/i);
  assert.deepEqual(calls, []);
});

test("a rejected path is marked as not allowed and shown only as text", () => {
  const rejected = artifact({ path: "../secret.txt", name: "secret.txt", state: "rejected", servable: false, content_url: null });
  const c = content(rejected);
  const root = container([head(c), body(c)]);
  assert.match(root.textContent, /ruta no permitida/);
  assert.match(root.textContent, /\.\.\/secret\.txt/);
  assert.equal(root.find((n) => n.tag === "img" || n.tag === "a" || n.tag === "iframe").length, 0);
});

test("a renderer that throws is reported in its place", () => {
  const c = content(artifact(), { registry: markdownRegistry(() => { throw new Error("boom"); }) });
  assert.match(body(c).textContent, /No se pudo mostrar el contenido/);
  assert.doesNotMatch(body(c).textContent, /boom/);
});

test("a file that is gone says it is no longer listed", () => {
  assert.match(body(content(null)).textContent, /ya no está en la lista de la etapa/);
});

test("the signature follows the file's version", () => {
  const sig = (o) => content(artifact(o)).signature;
  assert.equal(sig({}), sig({}));
  assert.notEqual(sig({}), sig({ modified_at: "2025-03-01T10:00:05+00:00" }));
  assert.notEqual(sig({}), sig({ size: 300 }));
  assert.notEqual(sig({}), sig({ state: "missing" }));
});

test("an html report asks for the whole viewer", () => {
  assert.equal(content(artifact({ extension: ".html" })).fit, true);
  assert.equal(content(artifact()).fit, false);
});

test("text from the journal is inserted as text, never as markup", () => {
  const hostile = artifact({ label: "<img src=x onerror=alert(1)>", path: "<b>x</b>.md", name: "<b>x</b>.md", origin: "unreferenced" });
  const c = content(hostile, { registry: registry.createRendererRegistry() });
  const root = container([head(c), body(c)]);
  assert.equal(root.find((n) => n.tag === "img" || n.tag === "b").length, 0);
  assert.match(root.textContent, /<img src=x onerror=alert\(1\)>/);
});

// -- content is fetched once per version of the file -----------------------

function fetchingRegistry() {
  const fetched = [];
  const reg = markdownRegistry((a, ctx) => {
    ctx.fetchText(a.content_url).then((text) => fetched.push(text), () => {});
    return helpers.h("p", {}, "contenido");
  });
  return { reg, fetched };
}

test("drawing an unchanged file again reuses the content already fetched", async () => {
  const { reg } = fetchingRegistry();
  let requests = 0;
  const contentCache = new Map();
  const context = { fetchText: async () => `versión ${++requests}` };
  for (let i = 0; i < 3; i++) content(artifact(), { registry: reg, context, contentCache }).body();
  await new Promise((r) => setImmediate(r));
  assert.equal(requests, 1);
});

test("a changed modification time or size fetches the content again", async () => {
  const { reg, fetched } = fetchingRegistry();
  let requests = 0;
  const contentCache = new Map();
  const context = { fetchText: async () => `versión ${++requests}` };
  const draw = (overrides) => content(artifact(overrides), { registry: reg, context, contentCache }).body();
  draw({});
  draw({ modified_at: "2025-03-01T10:00:05+00:00" });
  draw({ modified_at: "2025-03-01T10:00:05+00:00", size: 300 });
  draw({ modified_at: "2025-03-01T10:00:05+00:00", size: 300 });
  await new Promise((r) => setImmediate(r));
  assert.equal(requests, 3);
  assert.deepEqual(fetched, ["versión 1", "versión 2", "versión 3", "versión 3"]);
});

test("a failed fetch is not remembered", async () => {
  const { reg } = fetchingRegistry();
  let requests = 0;
  const contentCache = new Map();
  const context = { fetchText: async () => { requests += 1; throw new Error("sin red"); } };
  for (let i = 0; i < 2; i++) {
    content(artifact(), { registry: reg, context, contentCache }).body();
    await new Promise((r) => setImmediate(r));
  }
  assert.equal(requests, 2);
});

test("the fetches a draw starts are reported so the caller can wait for them", async () => {
  const { reg } = fetchingRegistry();
  const started = [];
  const context = { fetchText: async () => "texto" };
  content(artifact(), { registry: reg, context, contentCache: new Map(), onFetch: (p) => started.push(p) }).body();
  assert.equal(started.length, 1);
  assert.equal(await started[0], "texto");
});

test("the header shows the description and the skill that produced a declared file", () => {
  const text = head(content(artifact({ label: "Brief del proyecto", description: "Brief del proyecto", skill: "frame-initiative", auto: false }))).textContent;
  assert.match(text, /Brief del proyecto/);
  assert.match(text, /Skill: frame-initiative/);
  assert.doesNotMatch(text, /registro automático/);
});

test("the header of an automatically registered file says it has no description", () => {
  const text = head(content(artifact({ description: null, skill: "training-universe-builder", auto: true }))).textContent;
  assert.match(text, /registro automático/);
  assert.match(text, /Sin descripción/);
  assert.match(text, /Skill: training-universe-builder/);
});
