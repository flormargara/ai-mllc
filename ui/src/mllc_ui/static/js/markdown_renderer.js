// Renderer for `.md` artifacts: markdown drawn as HTML.
//
// The markdown is written by an agent, so it is never trusted. The text is
// parsed by `marked` and the resulting HTML goes through `DOMPurify` before
// anything reaches the page; the page only ever receives the node DOMPurify
// returns. If either library is missing or fails, the text is shown as plain
// text in a `<pre>` instead: there is no path that shows unsanitized markup.
//
// Both libraries are vendored (`static/vendor/`) and define the globals
// `marked` and `DOMPurify` when the page loads them.

import { fetchText as defaultFetchText, h } from "./helpers.js";
import { registerRenderer } from "./artifact_renderers.js";

// Anything that could reach out of the page (frames and media fetch from their
// `src`), submit data, or restyle the panel is dropped, besides what DOMPurify
// already removes (scripts, event handlers, `javascript:` links). Images stay,
// but only as files of the project: see `imageUrl`.
export const SANITIZE_CONFIG = Object.freeze({
  FORBID_TAGS: [
    "script", "style", "picture", "source", "video", "audio", "track",
    "iframe", "frame", "frameset", "object", "embed", "applet",
    "form", "input", "button", "textarea", "select", "option",
    "link", "meta", "base", "svg", "math",
  ],
  FORBID_ATTR: ["style", "srcset"],
  RETURN_DOM_FRAGMENT: true,
});

const ARTIFACTS_DIR = "mllc-artifacts";
const CONTENT_URL = /^api\/artifact-content\/([^/?#]+)\?/;
const HAS_SCHEME = /^[A-Za-z][A-Za-z0-9+.-]*:/;

/**
 * The project path an image reference names, read relative to the markdown
 * file at `markdownPath`, or `null` when it is not a plain relative path that
 * stays inside the project (a URL, an absolute path, a backslash, or `..`
 * climbing above the project root).
 */
export function resolveImagePath(markdownPath, src) {
  if (typeof markdownPath !== "string" || typeof src !== "string") return null;
  const raw = src.trim();
  if (raw === "" || HAS_SCHEME.test(raw) || /^[/?#]/.test(raw) || raw.includes("\\")) return null;
  let reference;
  try {
    reference = decodeURIComponent(raw.split(/[?#]/)[0]);
  } catch {
    return null;
  }
  if (reference.includes("\\") || reference.includes("\0")) return null;
  const segments = markdownPath.split("/").slice(0, -1).filter((s) => s !== "" && s !== ".");
  for (const part of reference.split("/")) {
    if (part === "" || part === ".") continue;
    if (part === "..") {
      if (segments.length === 0) return null;
      segments.pop();
    } else {
      segments.push(part);
    }
  }
  return segments.length > 0 ? segments.join("/") : null;
}

/**
 * The panel URL that serves the image `src` of the markdown `artifact`, or
 * `null`. The image is asked for under the stage whose artifacts directory
 * holds it (`mllc-artifacts/<stage>/…`), else under the markdown's own stage;
 * the server only sends it if that stage lists it.
 */
export function imageUrl(artifact, src) {
  const own = CONTENT_URL.exec(artifact?.content_url ?? "");
  const path = resolveImagePath(artifact?.path, src);
  if (!own || path === null) return null;
  const segments = path.split("/");
  const stage = segments[0] === ARTIFACTS_DIR && segments.length > 2 ? encodeURIComponent(segments[1]) : own[1];
  return `api/artifact-content/${stage}?path=${encodeURIComponent(path)}`;
}

const hooked = new WeakSet();
// The image URL rewriter for the sanitize call in progress (sanitizing is synchronous).
let rewriteImage = null;

/**
 * Links that remain leave the panel in a new context, without opener or
 * referrer; images point at the panel's own copy of the file, or lose their `src`.
 */
function prepareHooks(purify) {
  if (hooked.has(purify) || typeof purify.addHook !== "function") return;
  hooked.add(purify);
  purify.addHook("afterSanitizeAttributes", (node) => {
    if (node.nodeName === "A" && node.hasAttribute("href")) {
      node.setAttribute("target", "_blank");
      node.setAttribute("rel", "noopener noreferrer");
    } else if (node.nodeName === "IMG") {
      const url = rewriteImage?.(node.getAttribute("src"));
      if (url) node.setAttribute("src", url);
      else node.removeAttribute("src");
    }
  });
}

/** Images left without a source show nothing useful: drop them. */
function dropImagesWithoutSource(nodes) {
  if (typeof nodes?.querySelectorAll !== "function") return;
  for (const image of nodes.querySelectorAll("img:not([src])")) image.remove();
}

/** The sanitized nodes for a markdown text, or `null` when it cannot be done safely. */
function toSafeNodes(text, artifact, { marked, purify }) {
  if (typeof marked?.parse !== "function" || typeof purify?.sanitize !== "function") return null;
  try {
    prepareHooks(purify);
    const html = marked.parse(text, { async: false, gfm: true });
    if (typeof html !== "string") return null;
    rewriteImage = (src) => imageUrl(artifact, src);
    const nodes = purify.sanitize(html, SANITIZE_CONFIG);
    dropImagesWithoutSource(nodes);
    return nodes;
  } catch {
    return null;
  } finally {
    rewriteImage = null;
  }
}

function plainText(text) {
  return h("pre", { class: "markdown-plain" }, text);
}

/**
 * A markdown renderer. `getLibraries()` returns `{ marked, purify }`; it is asked
 * each time, so the renderer works whenever the libraries are ready.
 */
export function createMarkdownRenderer(getLibraries) {
  return function renderMarkdown(artifact, { fetchText = defaultFetchText } = {}) {
    const box = h("div", { class: "markdown-body" }, h("p", { class: "notice" }, "Cargando el contenido…"));
    fetchText(artifact.content_url).then(
      (text) => {
        const nodes = toSafeNodes(text, artifact, getLibraries());
        box.replaceChildren(...[nodes ?? plainText(text)]);
      },
      (error) => {
        box.replaceChildren(h("p", { class: "muted" }, `No se pudo leer el archivo: ${error?.message ?? "error desconocido"}`));
      },
    );
    return box;
  };
}

registerRenderer(
  [".md"],
  createMarkdownRenderer(() => ({ marked: globalThis.marked, purify: globalThis.DOMPurify })),
);
