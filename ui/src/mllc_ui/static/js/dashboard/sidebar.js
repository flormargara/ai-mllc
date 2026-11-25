// The sidebar: the seven stages in order, joined by a line, each with a dot in
// the colour of its status, its result count and the "siguiente" mark on the
// recommended one; "Historia" (the journal) below them. A click on a stage
// chooses it; Ctrl/Cmd+click also opens its main result beside the focused
// viewer.

import { STATUS_LABELS, h, stageLabel } from "../helpers.js";
import { besideClick, plural } from "./parts.js";

function step(stage, index, selected, onStage) {
  const isChosen = stage.stage === selected;
  const status = STATUS_LABELS[stage.status] ?? stage.status;
  const count = Number.isFinite(stage.result_count) ? stage.result_count : 0;
  const button = h("button", {
    type: "button",
    class: "step-button",
    "aria-current": isChosen ? "true" : null,
    "data-focus-key": `stage:${stage.stage}`,
    title: `${index + 1}. ${stageLabel(stage.stage)} · ${status} · ${plural(count, "resultado")}`,
  },
    h("span", { class: "step-dot", "aria-hidden": "true" }),
    h("span", { class: "step-name" }, stageLabel(stage.stage)),
    h("span", { class: "visually-hidden" }, `: ${status}`),
    stage.is_next ? h("span", { class: "step-next" }, "siguiente") : null,
    h("span", { class: "step-count", "aria-label": plural(count, "resultado") }, count));
  button.addEventListener("click", (event) => onStage(stage.stage, { side: besideClick(event) }));
  return h("li", { class: `step tone-${stage.status}${isChosen ? " step-chosen" : ""}`, "data-stage": stage.stage }, button);
}

/**
 * The sidebar for `data` (see `data.js`). `selected` is the chosen stage, or
 * null when Historia is chosen; `onStage(stage, { side })` and `onHistory()`
 * are told about each choice.
 */
export function renderSidebar(data, { selected = null, onStage = () => {}, onHistory = () => {} } = {}) {
  const history = h("button", {
    type: "button",
    class: `step-button history${selected === null ? " step-chosen" : ""}`,
    "aria-current": selected === null ? "true" : null,
    "data-history": "",
    "data-focus-key": "history",
    title: "Las entradas del journal, la más reciente arriba",
  },
    h("span", { class: "history-icon", "aria-hidden": "true" }, "↺"),
    h("span", { class: "step-name" }, "Historia"),
    h("span", { class: "step-count", "aria-label": plural(data.timeline.length, "entrada") }, data.timeline.length));
  history.addEventListener("click", () => onHistory());
  return [
    h("h2", { class: "side-title" }, "Etapas"),
    h("ol", { class: "steps", "aria-label": "Etapas de la iniciativa" },
      data.state.stages.map((stage, index) => step(stage, index, selected, onStage))),
    h("div", { class: "side-separator", "aria-hidden": "true" }),
    history,
  ];
}
