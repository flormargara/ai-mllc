// Renderers for images, text, csv tables and html reports.
//
// Each one registers itself in the artifact renderer registry when this module
// is imported (once, from `main.js`). None of them ever puts a file's content
// into the page as markup:
//   - images are `<img>` elements, so an svg is only ever drawn as a picture
//     and its scripts cannot run;
//   - text and csv are inserted as text nodes inside a monospace block;
//   - html goes in a sandboxed `<iframe>` that is given the address of the
//     file, never its content, and never the page's origin.

import { h } from "./helpers.js";
import { isText } from "./view_parts.js";
import { registerRenderer } from "./artifact_renderers.js";

export const IMAGE_EXTENSIONS = [".png", ".jpg", ".svg"];
export const TEXT_EXTENSIONS = [".sql", ".json", ".yml", ".log", ".txt"];
export const CSV_EXTENSIONS = [".csv"];
export const HTML_EXTENSIONS = [".html"];

// A report may run its own scripts, and nothing else: `allow-same-origin` is
// never added, so the frame cannot reach the page, its API or its storage.
export const HTML_SANDBOX = "allow-scripts";

const titleOf = (artifact) => (isText(artifact.label) ? artifact.label : artifact.name ?? artifact.path);

/** A monospace block whose text arrives later; `fill(text)` puts it in. */
function textBlock(loading) {
  const code = h("code", {}, loading);
  const pre = h("pre", { class: "artifact-text", tabindex: "0" }, code);
  return {
    pre,
    fill(text) {
      code.replaceChildren(document.createTextNode(text));
    },
  };
}

const READ_FAILED = "No se pudo cargar el contenido de este archivo.";
const EMPTY = "El archivo está vacío.";

export function imageRenderer(artifact) {
  return h("img", {
    class: "artifact-image",
    src: artifact.content_url,
    alt: titleOf(artifact),
    loading: "lazy",
  });
}

export function textRenderer(artifact, { fetchText }) {
  const block = textBlock("Cargando…");
  fetchText(artifact.content_url).then(
    (text) => (text === "" ? block.fill(EMPTY) : block.fill(text)),
    () => block.fill(READ_FAILED),
  );
  return block.pre;
}

export function csvRenderer(artifact, { fetchPreview }) {
  const block = textBlock("Cargando…");
  const notice = h("div", { class: "artifact-csv-notice" });
  const box = h("div", { class: "artifact-csv" }, notice, block.pre);
  fetchPreview(artifact.content_url).then(
    ({ text, truncated, lines }) => {
      block.fill(text === "" ? EMPTY : text);
      if (truncated) {
        notice.replaceChildren(
          h("p", { class: "note artifact-truncated", role: "status" },
            `Tabla truncada: se muestran las primeras ${lines} líneas; el resto del archivo no se muestra.`),
        );
      }
    },
    () => block.fill(READ_FAILED),
  );
  return box;
}

export function htmlRenderer(artifact) {
  return h("iframe", {
    class: "artifact-frame",
    src: artifact.content_url,
    sandbox: HTML_SANDBOX,
    referrerpolicy: "no-referrer",
    title: titleOf(artifact),
    loading: "lazy",
  });
}

registerRenderer(IMAGE_EXTENSIONS, imageRenderer);
registerRenderer(TEXT_EXTENSIONS, textRenderer);
registerRenderer(CSV_EXTENSIONS, csvRenderer);
registerRenderer(HTML_EXTENSIONS, htmlRenderer);
