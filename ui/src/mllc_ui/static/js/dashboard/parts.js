// Small pieces the dashboard's panels share: status pills, links that open a
// target in the viewer, panel headers and a few formatting helpers.

import { STATUS_LABELS, h, shortId } from "../helpers.js";
import { SELECTION_LABELS } from "../view_parts.js";

/** The tone of a result's selection; tones are the stage status names (see `pill`). */
const SELECTION_TONES = { vigente: "current", aceptado: "current", en_exploracion: "exploring" };

/** A status pill. `tone` is a stage status: current, needs_review, exploring, off_path or pending. */
export function pill(tone, text) {
  return h("span", { class: `pill tone-${tone}` }, text);
}

/** The pill of a stage status. */
export function statusPill(status) {
  return pill(status, STATUS_LABELS[status] ?? status);
}

export function selectionPill(result) {
  const label = SELECTION_LABELS[result.selection] ?? result.selection ?? "sin selección";
  return pill(SELECTION_TONES[result.selection] ?? "off_path", label);
}

/** The result's blocking golden rule evaluations. */
export function blockingRules(result) {
  return (result.rule_evaluations ?? []).filter((e) => e.blocking === true);
}

/** The pills that say where a result stands: its selection, and review or a blocking rule. */
export function resultPills(result) {
  return [
    selectionPill(result),
    result.validity === "requiere_revision" ? pill("needs_review", "Requiere revisión") : null,
    blockingRules(result).length > 0 ? pill("needs_review", "Regla bloqueante") : null,
  ].filter(Boolean);
}

/** Whether a click asked to open beside (Ctrl or Cmd held). */
export const besideClick = (event) => Boolean(event?.ctrlKey || event?.metaKey);

/**
 * A button that opens `target`: in the focused viewer, or beside it with
 * Ctrl/Cmd+click. `onOpen(target, { side })` is told.
 */
export function openButton(target, onOpen, props, ...children) {
  const button = h("button", { type: "button", ...props }, ...children);
  button.addEventListener("click", (event) => onOpen(target, { side: besideClick(event) }));
  return button;
}

/** The "abrir al lado" button for `target`; `name` says what it opens. */
export function besideButton(target, onOpen, name) {
  const button = h("button", {
    type: "button",
    class: "open-side",
    title: "Abrir al lado",
    "aria-label": `Abrir al lado: ${name}`,
  }, "⧉");
  button.addEventListener("click", () => onOpen(target, { side: true }));
  return button;
}

/** A result id, short, with the whole id as its tooltip. */
export function resultCode(resultId) {
  return h("code", { title: resultId }, shortId(resultId));
}

/** The header of a panel: a title, a gray subtitle and, on the right, an action or a badge. */
export function panelHead({ title, sub = null, aside = null, kind = null }) {
  return h("header", { class: "panel-head" },
    h("div", { class: "panel-head-text" },
      h("div", { class: "panel-title" }, kind ? h("span", { class: "panel-kind" }, kind) : null, h("span", { class: "panel-title-text" }, title)),
      sub ? h("div", { class: "panel-sub" }, sub) : null),
    aside ? h("div", { class: "panel-aside" }, aside) : null);
}

export function plural(count, one, many = `${one}s`) {
  return `${count} ${count === 1 ? one : many}`;
}

export function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** The name a file is shown by: its label, else its name, else its path. */
export function fileTitle(artifact) {
  const label = typeof artifact.label === "string" && artifact.label.trim() !== "" ? artifact.label : null;
  return label ?? artifact.name ?? artifact.path;
}

/** Marks for a file that cannot be shown. */
export function stateMarks(artifact) {
  return [
    artifact.state === "missing" ? pill("needs_review", "archivo no encontrado") : null,
    artifact.state === "rejected" ? pill("needs_review", "ruta no permitida") : null,
  ].filter(Boolean);
}

/** Whether the core registered the file on its own: the agent left it unreferenced. */
export const isAutoRegistered = (artifact) => artifact.auto === true;

/** The skill that produced a file, when its reference records one. */
export function skillOf(artifact) {
  return typeof artifact.skill === "string" && artifact.skill.trim() !== "" ? artifact.skill : null;
}

/** Marks for a file that cannot be shown, that no result references, or that was registered automatically. */
export function fileMarks(artifact) {
  return [
    ...stateMarks(artifact),
    artifact.origin === "unreferenced" ? pill("pending", "sin referenciar") : null,
    isAutoRegistered(artifact) ? pill("off_path", "registro automático") : null,
  ].filter(Boolean);
}
