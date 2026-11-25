// What the viewer shows for a stage file: in the header its path and the
// result that produced it (or "sin referenciar"); in the body its content as
// it is on disk now, drawn by the renderer registry (`../artifact_renderers.js`).
//
// With a `contentCache` (a Map), a file's content is fetched once per version
// (its size and modification time), so drawing a file that did not change
// does not ask the server again.
//
// Everything is inserted as text nodes: names, labels and paths come from the journal.

import { fetchPreview, fetchText, formatDateTime, h, stageLabel } from "../helpers.js";
import { renderers } from "../artifact_renderers.js";
import { isText } from "../view_parts.js";
import { resultTarget } from "./model.js";
import { besideButton, fileTitle, formatSize, isAutoRegistered, openButton, pill, resultCode, selectionPill, skillOf, stateMarks } from "./parts.js";

const ON_DISK_NOTICE = "Se muestra el contenido actual en disco, no el del momento en que se registró el resultado.";

const FILLS_THE_VIEWER = [".html"];

const versionOf = (artifact) => `${artifact.path}|${artifact.size}|${artifact.modified_at}|${artifact.state}`;

/** The renderer context, with each fetch remembered per file version when there is a cache. */
function contextFor(stage, artifact, { context, contentCache, onFetch }) {
  if (!contentCache) return context;
  const version = `${stage}|${versionOf(artifact)}`;
  const cached = (kind, fetcher) => (url) => {
    const key = `${kind}|${version}`;
    let request = contentCache.get(key);
    if (!request) {
      request = Promise.resolve(fetcher(url));
      contentCache.set(key, request);
      request.catch(() => {
        if (contentCache.get(key) === request) contentCache.delete(key);
      });
    }
    onFetch?.(request);
    return request;
  };
  const wrapped = { ...context };
  if (context.fetchText) wrapped.fetchText = cached("text", context.fetchText);
  if (context.fetchPreview) wrapped.fetchPreview = cached("preview", context.fetchPreview);
  return wrapped;
}

/** The output of a renderer as a list of nodes; a renderer that fails is reported in its place. */
function rendered(render, artifact, context) {
  try {
    return [render(artifact, context)].flat().filter(Boolean);
  } catch {
    return [h("p", { class: "muted" }, "No se pudo mostrar el contenido de este archivo.")];
  }
}

function origin(stage, producer, artifact, onOpen) {
  if (artifact.origin === "unreferenced" || !isText(artifact.result_id)) {
    return h("span", { class: "origin" }, pill("pending", "sin referenciar"), " ningún resultado lo referencia");
  }
  const target = resultTarget(stage, artifact.result_id);
  const link = openButton(target, onOpen, { class: "link", title: "Ctrl/Cmd+clic: abrir al lado" },
    `${stageLabel(stage)} · `, resultCode(artifact.result_id));
  return h("span", { class: "origin" }, "Lo produjo ", link,
    besideButton(target, onOpen, `${stageLabel(stage)} · ${artifact.result_id}`),
    producer ? selectionPill(producer) : null);
}

/** What the reference says about the file: the skill that produced it and, when registered automatically, that it has no description. */
function provenance(artifact) {
  const skill = skillOf(artifact);
  const parts = [
    isAutoRegistered(artifact) ? "Sin descripción: el agente no lo referenció y se registró automáticamente" : null,
    skill ? `Skill: ${skill}` : null,
  ].filter(Boolean);
  return parts.length ? h("span", { class: "provenance" }, parts.join(" · ")) : null;
}

function facts(artifact) {
  if (artifact.state !== "found") return null;
  const parts = [];
  if (Number.isFinite(artifact.size)) parts.push(formatSize(artifact.size));
  if (isText(artifact.modified_at)) parts.push(`modificado ${formatDateTime(artifact.modified_at)}`);
  return parts.length ? h("span", {}, parts.join(" · ")) : null;
}

function unavailable(artifact) {
  if (artifact.state === "missing") {
    return h("p", { class: "muted" }, "Archivo no encontrado: el resultado lo referencia, pero no está en disco.");
  }
  return h("p", { class: "muted" }, "Ruta no permitida: queda fuera de la raíz del proyecto y no se lee.");
}

/**
 * The viewer content for a resolved file target (see `model.resolveTarget`):
 * `{ kind, title, sub, aside, signature, fit, body() }`. `options` may carry
 * `onOpen(target)`, the renderer `registry`, the renderer `context`,
 * a `contentCache` and `onFetch` (told about every fetch a draw starts).
 */
export function fileView({ target, artifact, producer }, options = {}) {
  const stage = target.stage;
  if (!artifact) {
    return {
      kind: "Archivo",
      title: target.ref.split("/").at(-1),
      sub: h("code", {}, target.ref),
      aside: null,
      signature: "gone",
      fit: false,
      body: () => h("p", { class: "muted" }, "El archivo ya no está en la lista de la etapa."),
    };
  }
  const onOpen = options.onOpen ?? (() => {});
  const registry = options.registry ?? renderers;
  const resolvedOptions = {
    context: options.context ?? { fetchText, fetchPreview },
    contentCache: options.contentCache ?? null,
    onFetch: options.onFetch ?? null,
  };
  return {
    kind: "Archivo",
    title: fileTitle(artifact),
    sub: [h("code", { class: "path" }, artifact.path), origin(stage, producer, artifact, onOpen), provenance(artifact), facts(artifact)].filter(Boolean),
    aside: [...stateMarks(artifact), isAutoRegistered(artifact) ? pill("off_path", "registro automático") : null].filter(Boolean),
    signature: versionOf(artifact),
    fit: artifact.state === "found" && FILLS_THE_VIEWER.includes(String(artifact.extension ?? "").toLowerCase()),
    body() {
      if (artifact.state !== "found") return unavailable(artifact);
      const chosen = registry.resolve(artifact);
      return [
        h("p", { class: "note" }, ON_DISK_NOTICE),
        h("div", { class: "file-content" }, rendered(chosen.render, artifact, contextFor(stage, artifact, resolvedOptions))),
      ];
    },
  };
}
