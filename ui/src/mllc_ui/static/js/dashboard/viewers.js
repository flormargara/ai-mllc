// The viewers area: a bar and a grid of viewers side by side. As many as the
// window has room for are visible (three: one big on the left and two stacked
// on the right; two in halves; or one); the others fold into thin tabs in the
// bar, next to the `visible/capacity` count and a short hint. Which viewer is
// visible, folded or focused follows the rules in `tiling.js`.
//
// Every open viewer, folded or not, is refreshed with the data and keeps its
// content and its scroll.

import { h, shortId, stageLabel } from "../helpers.js";
import { besideClick } from "./parts.js";
import * as tiling from "./tiling.js";
import { keyOf, targetOf } from "./model.js";
import { createViewer } from "./viewer.js";

const NOTHING_SHOWN = "Elegí un resultado, una decisión o un archivo de la lista.";
const TAB_KINDS = { result: "resultado", file: "archivo", stage: "etapa" };

function tabLabel(target) {
  if (target.kind === "file") return target.ref.split("/").at(-1);
  if (target.kind === "stage") return stageLabel(target.stage);
  return `${stageLabel(target.stage)} · ${shortId(target.ref)}`;
}

/**
 * `getData()` gives the dashboard data the viewers draw; `capacity` how many
 * fit at first (see `tiling.capacityFor`); `viewer` the options every viewer
 * gets (see `viewer.js`); `leading()` nodes to put at the start of the bar;
 * `onChange()` is told when the open viewers or the focus change.
 */
export function createViewers({ getData, capacity, viewer: viewerOptions = {}, leading = () => null, onChange = () => {} }) {
  const contentCache = viewerOptions.contentCache ?? new Map();
  const bar = h("div", { class: "viewer-bar" });
  const none = h("div", { class: "panel viewer-none muted" }, NOTHING_SHOWN);
  const grid = h("div", { class: "viewer-grid viewer-grid-n0" }, none);
  const element = h("section", { class: "viewers", "aria-label": "Visores" }, bar, grid);
  const open = new Map(); // key -> { target, viewer }
  let state = tiling.empty(capacity);

  function drawBar() {
    const tabs = state.folded.map((key) => {
      const { target } = open.get(key);
      const label = tabLabel(target);
      const main = h("button", { type: "button", class: "viewer-tab-main", title: `Mostrar ${label}` },
        h("span", { class: "viewer-tab-kind" }, TAB_KINDS[target.kind] ?? target.kind),
        h("span", { class: "viewer-tab-label" }, label));
      main.addEventListener("click", (event) => show(target, { side: besideClick(event) }));
      const close = h("button", {
        type: "button", class: "viewer-tab-close", title: "Cerrar", "aria-label": `Cerrar ${label}`,
      }, "✕");
      close.addEventListener("click", () => apply(tiling.close(state, key)));
      return h("span", { class: "viewer-tab", "data-viewer-key": key }, main, close);
    });
    bar.replaceChildren(...[
      leading(),
      h("span", { class: "viewer-bar-label" }, "Visores",
        h("span", { class: "count", title: "Visibles / capacidad" }, `${state.visible.length}/${state.capacity}`)),
      tabs.length ? h("span", { class: "viewer-tabs" }, tabs) : null,
      h("span", { class: "spacer" }),
      h("span", { class: "viewer-hint" }, "Ctrl/Cmd+clic o ⧉ abre al lado"),
    ].flat().filter(Boolean));
  }

  /** Mark where each viewer sits and which has the focus; draws no content. */
  function layout() {
    const canSolo = state.visible.length > 1;
    for (const [key, { viewer }] of open) {
      viewer.place(state.visible.indexOf(key), { focused: key === state.focus, canSolo });
    }
    grid.setAttribute("class", `viewer-grid viewer-grid-n${state.visible.length}`);
    none.hidden = open.size > 0;
    drawBar();
  }

  function create(key, target) {
    const viewer = createViewer({
      ...viewerOptions,
      contentCache,
      onOpen: (next, options) => show(next, options),
      onClose: () => apply(tiling.close(state, key)),
      onSolo: () => apply(tiling.solo(state, key)),
    });
    viewer.element.addEventListener("pointerdown", () => focus(key));
    viewer.element.addEventListener("focusin", () => focus(key));
    viewer.show(target, getData());
    grid.append(viewer.element);
    open.set(key, { target, viewer });
  }

  /** Move to `next`, adding and removing viewers to match, and tell. */
  function apply(next, pending = new Map()) {
    state = next;
    const keys = new Set(tiling.openKeys(state));
    for (const [key, { viewer }] of open) {
      if (keys.has(key)) continue;
      viewer.element.remove();
      open.delete(key);
    }
    for (const key of keys) if (!open.has(key)) create(key, pending.get(key));
    layout();
    onChange();
  }

  function focus(key) {
    if (state.focus === key) return;
    apply(tiling.focus(state, key));
  }

  /** Open `target`: in the focused viewer, or beside it with `side` (see `tiling.open`). */
  function show(target, { side = false } = {}) {
    const key = keyOf(target);
    apply(tiling.open(state, key, { side }), new Map([[key, target]]));
  }

  return {
    element,
    open: show,
    /**
     * Open the viewers of a kept layout `{ visible, folded, focus }` of target
     * keys (see `address.js`), fitted to the room there is, closing the others.
     */
    restore({ visible = [], folded = [], focus = null }) {
      const known = (keys) => keys.filter((key) => targetOf(key));
      const kept = { visible: known(visible), folded: known(folded), focus };
      const targets = new Map([...kept.visible, ...kept.folded].map((key) => [key, targetOf(key)]));
      apply(tiling.restore(state.capacity, kept), targets);
    },
    /** The open viewers as `{ visible, folded, focus }` of target keys. */
    layout: () => ({ visible: [...state.visible], folded: [...state.folded], focus: state.focus }),
    /** Redraw every open viewer, folded ones too, with `data`. */
    update(data) {
      for (const { viewer } of open.values()) viewer.update(data);
    },
    /** The window changed size: room for `capacity` viewers. */
    setCapacity(next) {
      if (next !== state.capacity) apply(tiling.withCapacity(state, next));
    },
    capacity: () => state.capacity,
    /** The focused viewer's target, or null. */
    focused: () => open.get(state.focus)?.target ?? null,
    /** The keys of the visible viewers. */
    visibleKeys: () => [...state.visible],
  };
}
