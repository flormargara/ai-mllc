import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { before, test } from "node:test";
import { readFileSync } from "node:fs";

import { installFakeDom } from "./fake_dom.mjs";

const require = createRequire(import.meta.url);
const STATIC = new URL("../../src/mllc_ui/static/", import.meta.url);

let markdown, registry, marked;

before(async () => {
  installFakeDom();
  // The real markdown parser, exactly as the page ships it.
  marked = require(new URL("vendor/marked.js", STATIC).pathname);
  registry = await import("../../src/mllc_ui/static/js/artifact_renderers.js");
  markdown = await import("../../src/mllc_ui/static/js/markdown_renderer.js");
});

const flush = () => new Promise((resolve) => setTimeout(resolve, 0));

function artifact(overrides = {}) {
  return {
    path: "mllc-artifacts/intake/brief.md",
    name: "brief.md",
    extension: ".md",
    state: "found",
    servable: true,
    content_url: "api/artifact-content/intake?path=x",
    ...overrides,
  };
}

/** A sanitizer that records what it is given and hands back a marked node. */
function recordingPurify() {
  const purify = {
    calls: [],
    hooks: [],
    sanitize(html, config) {
      purify.calls.push({ html, config });
      const node = document.createElement("div");
      node.setAttribute("data-sanitized", "yes");
      return node;
    },
    addHook(name, hook) {
      purify.hooks.push({ name, hook });
    },
  };
  return purify;
}

const sanitizedNodes = (box) => box.find((n) => n.attributes["data-sanitized"] === "yes");

async function draw(text, libraries) {
  const render = markdown.createMarkdownRenderer(() => libraries);
  const box = render(artifact(), { fetchText: async () => text });
  await flush();
  return box;
}

const SAMPLE = [
  "# Título",
  "",
  "| a | b |",
  "| - | - |",
  "| 1 | 2 |",
  "",
  "```sql",
  "select 1;",
  "```",
  "",
  "- uno",
  "- dos",
].join("\n");

test("a markdown artifact is registered for the .md extension in the renderer registry", () => {
  const chosen = registry.renderers.resolve(artifact());
  assert.equal(chosen.isDefault, false);
  assert.equal(registry.renderers.resolve(artifact({ extension: ".txt" })).isDefault, true);
});

test("the page's entry point loads the markdown renderer", () => {
  const main = readFileSync(new URL("js/main.js", STATIC), "utf8");
  assert.match(main, /import\s+"\.\/markdown_renderer\.js"/);
});

test("markdown is parsed by marked and the result is sanitized before anything is shown", async () => {
  const purify = recordingPurify();
  const box = await draw(SAMPLE, { marked, purify });
  assert.equal(purify.calls.length, 1);
  const html = purify.calls[0].html;
  assert.match(html, /<h1[^>]*>Título<\/h1>/);
  assert.match(html, /<table>/);
  assert.match(html, /<pre><code class="language-sql">select 1;/);
  assert.match(html, /<li>uno<\/li>/);
  // What the box holds is what the sanitizer returned, not the parser's output.
  assert.equal(sanitizedNodes(box).length, 1);
  assert.doesNotMatch(box.textContent, /<h1|<table/);
});

test("hostile markdown reaches the sanitizer and is never put on the page as it came", async () => {
  const hostile = [
    "<script>window.pwned = 1</script>",
    '<img src=x onerror="window.pwned = 2">',
    "[clic](javascript:window.pwned=3)",
    '<a href="javascript:window.pwned=4">otro</a>',
    "<svg onload=window.pwned=5></svg>",
  ].join("\n\n");
  const purify = recordingPurify();
  const box = await draw(hostile, { marked, purify });
  assert.equal(purify.calls.length, 1);
  assert.equal(sanitizedNodes(box).length, 1);
  // Only the sanitizer's node is in the box: no element of the hostile text is.
  assert.deepEqual(box.find((n) => ["script", "img", "a", "svg"].includes(n.tag)), []);
  assert.equal(globalThis.pwned, undefined);
});

test("the sanitizer is asked to drop what could reach out of the page or restyle it", async () => {
  const purify = recordingPurify();
  await draw("hola", { marked, purify });
  const { config } = purify.calls[0];
  for (const tag of ["style", "form", "iframe", "object", "embed", "script", "picture", "source"]) {
    assert.ok(config.FORBID_TAGS.includes(tag), `${tag} should be forbidden`);
  }
  assert.ok(!config.FORBID_TAGS.includes("img"), "images are kept and their source is rewritten");
  assert.ok(config.FORBID_ATTR.includes("style"));
  assert.ok(config.FORBID_ATTR.includes("srcset"));
  assert.equal(config.RETURN_DOM_FRAGMENT, true);
});

test("an image reference is read relative to the markdown file and stays inside the project", () => {
  const md = "mllc-artifacts/model/reporte.md";
  const cases = [
    ["curva.png", "mllc-artifacts/model/curva.png"],
    ["./plots/curva.png", "mllc-artifacts/model/plots/curva.png"],
    ["../features/importancia.png", "mllc-artifacts/features/importancia.png"],
    ["../../docs/a.png", "docs/a.png"],
    ["curva%20roc.png", "mllc-artifacts/model/curva roc.png"],
    ["curva.png?v=2#x", "mllc-artifacts/model/curva.png"],
    ["../../../a.png", null],
    ["/etc/a.png", null],
    ["//host/a.png", null],
    ["http://host/a.png", null],
    ["data:image/png;base64,AAAA", null],
    ["javascript:alert(1)", null],
    ["a\\b.png", null],
    ["a%5Cb.png", null],
    ["", null],
    ["#frag", null],
  ];
  for (const [src, expected] of cases) {
    assert.equal(markdown.resolveImagePath(md, src), expected, src);
  }
});

test("an image is asked for under the stage whose artifacts directory holds it", () => {
  const md = artifact({ path: "mllc-artifacts/model/reporte.md", content_url: "api/artifact-content/model?path=x" });
  assert.equal(
    markdown.imageUrl(md, "curva.png"),
    "api/artifact-content/model?path=mllc-artifacts%2Fmodel%2Fcurva.png",
  );
  assert.equal(
    markdown.imageUrl(md, "../features/importancia.png"),
    "api/artifact-content/features?path=mllc-artifacts%2Ffeatures%2Fimportancia.png",
  );
  assert.equal(
    markdown.imageUrl(md, "../../docs/a.png"),
    "api/artifact-content/model?path=docs%2Fa.png",
  );
  assert.equal(markdown.imageUrl(md, "http://host/a.png"), null);
  assert.equal(markdown.imageUrl({ ...md, content_url: null }, "curva.png"), null);
});

test("links that survive sanitizing open in a new context without a referrer or opener", async () => {
  const purify = recordingPurify();
  await draw("[a](https://example.org)", { marked, purify });
  const hook = purify.hooks.find((h) => h.name === "afterSanitizeAttributes");
  assert.ok(hook, "a hook adjusts the links");
  const link = document.createElement("a");
  link.nodeName = "A";
  link.setAttribute("href", "https://example.org");
  link.hasAttribute = (name) => name in link.attributes;
  hook.hook(link);
  assert.equal(link.attributes.target, "_blank");
  assert.equal(link.attributes.rel, "noopener noreferrer");
});

test("without the sanitizer nothing is parsed into markup: the text is shown as text", async () => {
  const hostile = "<script>window.pwned = 1</script>\n\n# hola";
  for (const libraries of [{ marked }, { marked, purify: undefined }, { marked, purify: {} }]) {
    const box = await draw(hostile, libraries);
    assert.deepEqual(box.find((n) => ["script", "h1"].includes(n.tag)), []);
    const pre = box.find((n) => n.tag === "pre");
    assert.equal(pre.length, 1);
    assert.equal(pre[0].textContent, hostile);
  }
});

test("without the parser the text is shown as text", async () => {
  const box = await draw("# hola", { marked: undefined, purify: recordingPurify() });
  assert.equal(box.find((n) => n.tag === "pre")[0].textContent, "# hola");
});

test("a sanitizer that fails leaves the text as text", async () => {
  const purify = recordingPurify();
  purify.sanitize = () => {
    throw new Error("boom");
  };
  const box = await draw("<b>x</b>", { marked, purify });
  assert.equal(box.find((n) => n.tag === "pre")[0].textContent, "<b>x</b>");
});

test("while the file loads a notice is shown, and a failed read is reported", async () => {
  const render = markdown.createMarkdownRenderer(() => ({ marked, purify: recordingPurify() }));
  let reject;
  const pending = new Promise((_, r) => {
    reject = r;
  });
  const box = render(artifact(), { fetchText: () => pending });
  assert.match(box.textContent, /Cargando/);
  reject(new Error("Respuesta inesperada (500)."));
  await flush();
  assert.match(box.textContent, /No se pudo leer/);
  assert.match(box.textContent, /Respuesta inesperada \(500\)\./);
  assert.deepEqual(box.find((n) => n.tag === "pre"), []);
});
