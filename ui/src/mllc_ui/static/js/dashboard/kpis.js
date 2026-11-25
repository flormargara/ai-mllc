// The KPI strip: the next stage (with a bar for the path done so far), the
// results (and how many are current), the decisions (and the last one) and the
// blockers (results that require review). The next stage and each blocker can
// be clicked.

import { h, stageLabel } from "../helpers.js";
import { kpiFigures } from "./model.js";
import { besideClick, plural } from "./parts.js";

function kpi({ name, label, value, sub, tone = null, action = null, bar = null }) {
  const tag = action ? "button" : "div";
  const node = h(tag, {
    type: action ? "button" : null,
    class: `panel kpi${tone ? ` kpi-${tone}` : ""}${action ? " kpi-action" : ""}`,
    "data-kpi": name,
    "data-focus-key": action ? `kpi:${name}` : null,
  },
    h("span", { class: "kpi-label" }, label),
    h("span", { class: "kpi-row" }, h("span", { class: "kpi-value" }, value), h("span", { class: "kpi-sub" }, sub)),
    bar);
  if (action) node.addEventListener("click", (event) => action({ side: besideClick(event) }));
  return node;
}

/** A thin bar `fraction` full. Its width goes through the CSSOM: the page allows no style attributes. */
function progressBar(fraction) {
  const fill = h("span", { class: "bar-fill" });
  fill.style.width = `${Math.round(Math.max(0, Math.min(1, fraction)) * 100)}%`;
  return h("span", { class: "bar", "aria-hidden": "true" }, fill);
}

function blockerSub(blockers, onBlocker) {
  if (blockers.length === 0) return "nada que revisar";
  return [
    "requieren revisión: ",
    blockers.map((blocker, index) => {
      const button = h("button", {
        type: "button",
        class: "link",
        "data-blocker": blocker.result_id,
        "data-focus-key": `blocker:${blocker.result_id}`,
        title: "Abrir el resultado que requiere revisión",
      }, stageLabel(blocker.stage));
      button.addEventListener("click", (event) => onBlocker(blocker, { side: besideClick(event) }));
      return [index > 0 ? ", " : null, button];
    }),
  ].flat(2);
}

/**
 * The strip for `data` (see `data.js`). `onStage(stage, { side })` opens the
 * next stage; `onBlocker(blocker, { side })` opens a blocked result; `side`
 * says the click asked for a viewer beside the focused one.
 */
export function renderKpis(data, { onStage = () => {}, onBlocker = () => {} } = {}) {
  const k = kpiFigures(data);
  const last = k.lastDecision;
  const blockers = kpi({
    name: "blockers",
    label: "Bloqueos",
    value: k.blockers.length,
    sub: blockerSub(k.blockers, onBlocker),
    tone: k.blockers.length ? "warn" : "ok",
  });
  return [
    kpi({
      name: "next",
      label: "Etapa siguiente",
      value: k.next ? stageLabel(k.next) : "Ninguna",
      sub: `${k.onPath} de ${k.stageCount} en el camino vigente`,
      action: k.next ? (options) => onStage(k.next, options) : null,
      bar: progressBar(k.stageCount ? k.onPath / k.stageCount : 0),
    }),
    kpi({ name: "results", label: "Resultados", value: k.results, sub: plural(k.current, "vigente") }),
    kpi({
      name: "decisions",
      label: "Decisiones",
      value: k.decisions,
      sub: last ? `última: ${last.decision ?? "sin dato"}${last.stage ? ` en ${stageLabel(last.stage)}` : ""}` : "ninguna todavía",
    }),
    blockers,
  ];
}
