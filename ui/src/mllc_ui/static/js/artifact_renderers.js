// Renderers for stage artifacts, keyed by file type.
//
// The artifacts view asks the registry which renderer draws an artifact and
// calls it when the artifact is opened. Anything without a renderer of its
// own gets the default one, which shows the name and path only.
//
// To show a type's content, register a renderer from a module of its own and
// import that module once from `main.js`:
//
//   import { registerRenderer } from "./artifact_renderers.js";
//   registerRenderer([".md"], (artifact, { fetchText }) => {
//     const box = document.createElement("div");
//     fetchText(artifact.content_url).then((text) => { box.textContent = text; });
//     return box;
//   });
//
// A renderer is `render(artifact, context) -> Node | Node[] | null`:
//   artifact  one entry of `api/artifacts/<stage>`: path, name, label,
//             extension, state, size, modified_at, content_url, ...
//   context   { fetchText(url) }, to read `artifact.content_url`
// It may return a node it fills in later. A renderer is only chosen for an
// artifact that was found on disk and whose type the server will send
// (`servable`); the `extensions` are lower case with their dot.

import { h } from "./helpers.js";

/** The default renderer: the path of the file, with a note that no content is shown. */
export function nameAndPathRenderer(artifact) {
  return [
    h("p", { class: "artifact-path" }, h("code", {}, artifact.path)),
    artifact.state === "found"
      ? h("p", { class: "muted" }, "Solo se muestran el nombre y la ruta de este archivo.")
      : null,
  ];
}

export function createRendererRegistry(defaultRenderer = nameAndPathRenderer) {
  const byExtension = new Map();

  return {
    /** Draw files of these extensions with `render`; a later call replaces an earlier one. */
    register(extensions, render) {
      if (!Array.isArray(extensions) || extensions.length === 0) {
        throw new TypeError("extensions must be a non-empty list");
      }
      if (typeof render !== "function") throw new TypeError("a renderer must be a function");
      for (const extension of extensions) byExtension.set(String(extension).toLowerCase(), render);
    },

    /** `{ render, isDefault }` for an artifact. */
    resolve(artifact) {
      if (artifact?.state === "found" && artifact.servable === true) {
        const render = byExtension.get(String(artifact.extension ?? "").toLowerCase());
        if (render) return { render, isDefault: false };
      }
      return { render: defaultRenderer, isDefault: true };
    },
  };
}

/** The registry the page uses. */
export const renderers = createRendererRegistry();

export function registerRenderer(extensions, render) {
  renderers.register(extensions, render);
}
