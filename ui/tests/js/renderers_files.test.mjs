import assert from "node:assert/strict";
import { before, test } from "node:test";

import { container, installFakeDom } from "./fake_dom.mjs";

let files, registry, helpers, fileView, model;

before(async () => {
  installFakeDom();
  files = await import("../../src/mllc_ui/static/js/renderers_files.js");
  registry = await import("../../src/mllc_ui/static/js/artifact_renderers.js");
  helpers = await import("../../src/mllc_ui/static/js/helpers.js");
  fileView = await import("../../src/mllc_ui/static/js/dashboard/file_view.js");
  model = await import("../../src/mllc_ui/static/js/dashboard/model.js");
});

function artifact(extension, overrides = {}) {
  const name = `archivo${extension}`;
  return {
    path: `mllc-artifacts/model/${name}`,
    name,
    label: null,
    extension,
    origin: "unreferenced",
    state: "found",
    result_id: null,
    selection: null,
    servable: true,
    content_url: `api/artifact-content/model?path=${encodeURIComponent(name)}`,
    size: 10,
    modified_at: "2025-03-01T10:00:00+00:00",
    ...overrides,
  };
}

const settle = () => new Promise((resolve) => setImmediate(resolve));
const all = (root, tag) => root.find((n) => n.tag === tag);
const draw = (node) => container([node].flat().filter(Boolean));

// -- which types get a renderer ------------------------------------------

test("every image, text, csv and html type is drawn by a renderer of its own", () => {
  for (const extension of [".png", ".jpg", ".svg", ".sql", ".json", ".yml", ".log", ".txt", ".csv", ".html"]) {
    assert.equal(registry.renderers.resolve(artifact(extension)).isDefault, false, extension);
  }
});

test("other types keep showing their name and path only", () => {
  for (const extension of [".ipynb", ".py", ".pkl", ".parquet", ".svgz", ""]) {
    assert.equal(registry.renderers.resolve(artifact(extension)).isDefault, true, extension);
  }
});

test("a file that is missing, rejected or not servable is never handed to these renderers", () => {
  for (const odd of [
    artifact(".png", { state: "missing", servable: false, content_url: null }),
    artifact(".html", { state: "rejected", servable: false, content_url: null }),
    artifact(".csv", { servable: false, content_url: null }),
  ]) {
    assert.equal(registry.renderers.resolve(odd).isDefault, true);
  }
});

// -- images ----------------------------------------------------------------

test("an image is drawn as an <img> pointing at the served content", () => {
  for (const extension of [".png", ".jpg", ".svg"]) {
    const item = artifact(extension);
    const root = draw(files.imageRenderer(item));
    const [img] = all(root, "img");
    assert.ok(img, extension);
    assert.equal(img.attributes.src, item.content_url);
    assert.ok(img.attributes.alt.length > 0, "an image needs a text alternative");
  }
});

test("an svg is never embedded as markup: no inline svg, script, object or iframe", () => {
  const root = draw(files.imageRenderer(artifact(".svg")));
  for (const tag of ["svg", "script", "object", "embed", "iframe"]) {
    assert.equal(all(root, tag).length, 0, tag);
  }
});

test("the alternative text of an image is its label, or else its name", () => {
  const labelled = draw(files.imageRenderer(artifact(".png", { label: "Curva ROC" })));
  assert.equal(all(labelled, "img")[0].attributes.alt, "Curva ROC");
  const plain = draw(files.imageRenderer(artifact(".png")));
  assert.equal(all(plain, "img")[0].attributes.alt, "archivo.png");
});

// -- text ------------------------------------------------------------------

test("text is drawn in a monospace block once it has been read", async () => {
  const seen = [];
  const fetchText = async (url) => (seen.push(url), "SELECT 1;\nFROM t;");
  const item = artifact(".sql");
  const root = draw(files.textRenderer(item, { fetchText }));
  await settle();
  assert.deepEqual(seen, [item.content_url]);
  const [pre] = all(root, "pre");
  assert.match(pre.attributes.class, /artifact-text/);
  assert.equal(all(pre, "code").length, 1);
  assert.equal(pre.textContent, "SELECT 1;\nFROM t;");
});

test("text is inserted as text, so markup inside a file is shown and never run", async () => {
  const hostile = '<img src=x onerror="alert(1)"><script>alert(2)</script>';
  const root = draw(files.textRenderer(artifact(".txt"), { fetchText: async () => hostile }));
  await settle();
  assert.equal(all(root, "script").length, 0);
  assert.equal(all(root, "img").length, 0);
  assert.equal(root.textContent, hostile);
});

test("while text is being read the block says so, and a failure is reported instead of thrown", async () => {
  let release;
  const slow = new Promise((resolve) => (release = resolve));
  const root = draw(files.textRenderer(artifact(".log"), { fetchText: () => slow }));
  assert.match(root.textContent, /Cargando/);
  release("hecho");
  await settle();
  assert.equal(root.textContent, "hecho");

  const failed = draw(files.textRenderer(artifact(".log"), { fetchText: async () => { throw new Error("boom"); } }));
  await settle();
  assert.match(failed.textContent, /No se pudo cargar/);
  assert.doesNotMatch(failed.textContent, /boom/);
});

test("an empty text file says it is empty", async () => {
  const root = draw(files.textRenderer(artifact(".txt"), { fetchText: async () => "" }));
  await settle();
  assert.match(root.textContent, /vacío/);
});

// -- csv -------------------------------------------------------------------

test("a whole csv is shown as text with no truncation notice", async () => {
  const fetchPreview = async () => ({ text: "a,b\n1,2\n", truncated: false, lines: 2 });
  const root = draw(files.csvRenderer(artifact(".csv"), { fetchPreview }));
  await settle();
  const [pre] = all(root, "pre");
  assert.equal(pre.textContent, "a,b\n1,2\n");
  assert.equal(all(root, "p").filter((p) => /trunc|primeras/i.test(p.textContent)).length, 0);
});

test("a cut csv shows a visible notice with the number of lines shown", async () => {
  const fetchPreview = async () => ({ text: "a,b\n1,2\n", truncated: true, lines: 200 });
  const root = draw(files.csvRenderer(artifact(".csv"), { fetchPreview }));
  await settle();
  const notice = all(root, "p").find((p) => /primeras 200 líneas/.test(p.textContent));
  assert.ok(notice, "the notice names how many lines are shown");
  assert.match(notice.attributes.class, /artifact-truncated/);
  assert.match(notice.textContent, /truncad/i);
  assert.equal(all(root, "pre")[0].textContent, "a,b\n1,2\n");
});

test("the csv is inserted as text, never as markup", async () => {
  const hostile = "<script>alert(1)</script>,2\n";
  const root = draw(files.csvRenderer(artifact(".csv"), { fetchPreview: async () => ({ text: hostile, truncated: false, lines: 1 }) }));
  await settle();
  assert.equal(all(root, "script").length, 0);
});

test("a csv that cannot be read is reported", async () => {
  const root = draw(files.csvRenderer(artifact(".csv"), { fetchPreview: async () => { throw new Error("413"); } }));
  await settle();
  assert.match(root.textContent, /No se pudo cargar/);
});

// -- fetching a preview ------------------------------------------------------

test("fetchPreview reads the body and what the server says about truncation", async () => {
  const answer = (body, headers) => async () => new Response(body, { status: 200, headers });
  const cut = await helpers.fetchPreview("/x", answer("a\n", { "X-Mllc-Truncated": "true", "X-Mllc-Lines-Shown": "200" }));
  assert.deepEqual(cut, { text: "a\n", truncated: true, lines: 200 });
  const whole = await helpers.fetchPreview("/x", answer("a\n", { "X-Mllc-Truncated": "false", "X-Mllc-Lines-Shown": "1" }));
  assert.deepEqual(whole, { text: "a\n", truncated: false, lines: 1 });
  const silent = await helpers.fetchPreview("/x", answer("a\n", {}));
  assert.equal(silent.truncated, false);
});

test("fetchPreview rejects with the server's message on an error answer", async () => {
  const refuse = async () => new Response(JSON.stringify({ message: "No se sirve." }), { status: 404 });
  await assert.rejects(helpers.fetchPreview("/x", refuse), /No se sirve\./);
});

// -- html --------------------------------------------------------------------

test("html is framed in a sandbox that never grants the page's origin", () => {
  const item = artifact(".html");
  const root = draw(files.htmlRenderer(item));
  const [frame] = all(root, "iframe");
  assert.ok(frame);
  assert.equal(frame.attributes.src, item.content_url);
  assert.ok("sandbox" in frame.attributes, "the frame must carry a sandbox attribute");
  const flags = frame.attributes.sandbox.split(/\s+/).filter(Boolean);
  assert.ok(!flags.includes("allow-same-origin"));
  assert.deepEqual(flags.filter((f) => !["allow-scripts"].includes(f)), [], "nothing beyond scripts is allowed");
  assert.ok(frame.attributes.title.length > 0, "a frame needs a title");
  assert.equal(frame.attributes.referrerpolicy, "no-referrer");
});

test("html is never written into the page: no srcdoc and no inline markup", () => {
  const root = draw(files.htmlRenderer(artifact(".html")));
  const [frame] = all(root, "iframe");
  assert.ok(!("srcdoc" in frame.attributes));
  assert.equal(all(root, "script").length, 0);
});

// -- through the file viewer ------------------------------------------------

/** The viewer body for `item`, a file of the model stage. */
function fileBody(item, options = {}) {
  const stageData = { summary: { stage: "model" }, results: [], artifacts: [item] };
  const resolved = model.resolveTarget({ stages: { model: stageData } }, model.fileTarget("model", item.path));
  return container([fileView.fileView(resolved, options).body()].flat());
}

test("the file viewer draws an image, a text and a report with these renderers", async () => {
  const context = { fetchText: async () => "SELECT 1;", fetchPreview: async () => ({ text: "", truncated: false, lines: 0 }) };
  const roots = [artifact(".png"), artifact(".sql"), artifact(".html")].map((item) => fileBody(item, { context }));
  await settle();
  assert.equal(all(roots[0], "img").length, 1);
  assert.equal(all(roots[1], "pre").length, 1);
  assert.equal(all(roots[2], "iframe").length, 1);
});

test("the file viewer hands its renderers both ways of reading content", () => {
  // the default context is what the page uses: it must offer what the renderers call
  let received;
  const reg = registry.createRendererRegistry();
  reg.register([".csv"], (_, context) => ((received = context), null));
  fileBody(artifact(".csv"), { registry: reg });
  assert.equal(typeof received.fetchText, "function");
  assert.equal(typeof received.fetchPreview, "function");
});
