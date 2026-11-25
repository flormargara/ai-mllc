// The list column. With Historia chosen it shows the journal, most recent
// entry first. With a stage chosen it shows its results (the current one
// first), then the decisions on them, then its files, with the unreferenced
// ones last. A click on a row opens what it names in the focused viewer;
// Ctrl/Cmd+click, or the row's "abrir al lado" button (⧉), opens it beside.
//
// Everything is inserted as text nodes: the journal is written by an agent.

import { formatDateTime, h, shortId, stageLabel } from "../helpers.js";
import { isText } from "../view_parts.js";
import { fileTarget, historyEntries, keyOf, resultTarget, stageEntries } from "./model.js";
import { besideButton, besideClick, fileMarks, fileTitle, plural, resultPills, skillOf, statusPill } from "./parts.js";
import { resultTitle } from "./result_view.js";

const KIND_LABELS = {
  initiative_created: "Iniciativa creada",
  result_recorded: "Resultado",
  decision_recorded: "Decisión",
  rule_evaluation_recorded: "Golden rule",
};

const KIND_ICONS = { initiative_created: "★", result_recorded: "◆", decision_recorded: "✓", rule_evaluation_recorded: "§" };

/**
 * One row. `target` is what it opens (none: not clickable); `attrs` are the
 * row's data attributes; `lead` goes before the text, `marks` after the title.
 */
function row({ target, title, sub = null, marks = [], lead = null, attrs = {}, extraClass = "" }, { activeKey, openKeys = [], onOpen }) {
  const key = keyOf(target);
  const isActive = key !== null && key === activeKey;
  const isOpen = !isActive && key !== null && openKeys.includes(key);
  const content = [
    lead,
    h("span", { class: "item-text" },
      h("span", { class: "item-title" }, title),
      sub || marks.length ? h("span", { class: "item-meta" }, marks, sub ? h("span", { class: "item-sub" }, sub) : null) : null),
  ];
  let main;
  if (target) {
    main = h("button", {
      type: "button",
      class: "item-main",
      "aria-current": isActive ? "true" : null,
      "data-focus-key": `item:${key}`,
    }, content);
    main.addEventListener("click", (event) => onOpen(target, { side: besideClick(event) }));
  } else {
    main = h("div", { class: "item-main" }, content);
  }
  const state = isActive ? " item-active" : isOpen ? " item-open" : "";
  return h("li", { class: `item${state}${extraClass}`, ...attrs },
    main, target ? besideButton(target, onOpen, title) : null);
}

function section(title, count, rows, empty) {
  return h("section", { class: "list-section" },
    h("h3", {}, title, " ", h("span", { class: "count" }, count)),
    rows.length ? h("ul", { class: "items" }, rows) : h("p", { class: "muted list-empty" }, empty));
}

function entryText(entry) {
  switch (entry.kind) {
    case "initiative_created":
      return `Iniciativa ${entry.initiative_id ?? ""}`.trim();
    case "result_recorded":
      return isText(entry.conclusion) ? entry.conclusion : `Resultado ${shortId(entry.result_id ?? "")}`;
    case "decision_recorded":
      return `${entry.decision ?? "decisión"}: ${isText(entry.rationale) ? entry.rationale : "sin justificación"}`;
    case "rule_evaluation_recorded":
      return `${entry.rule_id ?? "regla"} v${entry.rule_version ?? "?"} → ${entry.outcome ?? "sin dato"} (${entry.effective_force ?? "sin fuerza"})`;
    default:
      return entry.kind ?? "";
  }
}

function historyRow(entry, options) {
  const target = entry.stage && isText(entry.result_id) ? resultTarget(entry.stage, entry.result_id) : null;
  return row({
    target,
    lead: h("span", { class: `entry-icon entry-${entry.kind}`, "aria-hidden": "true" }, KIND_ICONS[entry.kind] ?? "•"),
    title: entryText(entry),
    sub: [`#${entry.seq}`, KIND_LABELS[entry.kind] ?? entry.kind, entry.stage ? stageLabel(entry.stage) : null,
      isText(entry.recorded_at) ? formatDateTime(entry.recorded_at) : null].filter(Boolean).join(" · "),
    attrs: { "data-seq": entry.seq, "data-kind": entry.kind, "data-stage": entry.stage },
  }, options);
}

function history(data, options) {
  const entries = historyEntries(data);
  return {
    title: "Historia",
    sub: `${plural(entries.length, "entrada")} del journal, la más reciente arriba`,
    aside: null,
    body: entries.length
      ? [h("ol", { class: "items", "aria-label": "Entradas del journal" }, entries.map((e) => historyRow(e, options)))]
      : [h("p", { class: "muted list-empty" }, "Todavía no hay entradas en el journal.")],
  };
}

function stageList(data, stage, options) {
  const { results, decisions, files, truncated } = stageEntries(data, stage);
  const summary = data.stages[stage]?.summary;
  const position = data.state.stages.findIndex((s) => s.stage === stage) + 1;
  const resultRows = results.map((r) => row({
    target: resultTarget(stage, r.result_id),
    title: resultTitle(r),
    marks: resultPills(r),
    sub: [shortId(r.result_id), isText(r.recorded_at) ? formatDateTime(r.recorded_at) : null].filter(Boolean).join(" · "),
    attrs: { "data-result-id": r.result_id },
  }, options));
  const decisionRows = decisions.map(({ decision, result }, index) => row({
    target: resultTarget(stage, result.result_id),
    lead: h("span", { class: "entry-icon entry-decision_recorded", "aria-hidden": "true" }, KIND_ICONS.decision_recorded),
    title: `${decision.decision ?? "decisión"}: ${isText(decision.rationale) ? decision.rationale : "sin justificación"}`,
    sub: [isText(decision.decided_by) ? decision.decided_by : null,
      isText(decision.recorded_at) ? formatDateTime(decision.recorded_at) : null,
      `sobre ${shortId(result.result_id)}`].filter(Boolean).join(" · "),
    attrs: { "data-decision": index },
  }, { ...options, activeKey: null, openKeys: [] }));
  const fileRows = files.map((a) => row({
    target: fileTarget(stage, a.path),
    lead: h("span", { class: "ext", "aria-hidden": "true" }, String(a.extension ?? "").replace(".", "").slice(0, 4) || "—"),
    title: fileTitle(a),
    marks: fileMarks(a),
    sub: [a.path, skillOf(a)].filter(Boolean).join(" · "),
    attrs: { "data-artifact-path": a.path },
    extraClass: a.origin === "unreferenced" ? " item-unreferenced" : "",
  }, options));
  const label = stageLabel(stage);
  return {
    title: position > 0 ? `${position}. ${label}` : label,
    sub: [plural(results.length, "resultado"), plural(decisions.length, "decisión", "decisiones"), plural(files.length, "archivo")].join(" · "),
    aside: summary ? statusPill(summary.status) : null,
    body: [
      section("Resultados", results.length, resultRows, "Esta etapa todavía no tiene resultados."),
      section("Decisiones", decisions.length, decisionRows, "Sin decisiones registradas."),
      section("Archivos", files.length, fileRows, "Esta etapa no tiene archivos."),
      truncated ? h("p", { class: "muted list-empty" }, "Hay más archivos de los que entran en la lista: solo se muestran los primeros.") : null,
    ].filter(Boolean),
  };
}

/**
 * The list for `data` (see `data.js`): `{ title, sub, aside, body }`.
 * `selected` is the chosen stage, or null for Historia; `activeKey` is the key
 * of what the focused viewer shows and `openKeys` those of the other visible
 * viewers; `onOpen(target, { side })` is told about each click.
 */
export function renderList(data, { selected = null, activeKey = null, openKeys = [], onOpen = () => {} } = {}) {
  const options = { activeKey, openKeys, onOpen };
  return selected ? stageList(data, selected, options) : history(data, options);
}
