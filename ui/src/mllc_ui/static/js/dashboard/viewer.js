// A viewer: one panel that shows a target (a result, a file or a stage with
// no result yet; see `model.js`). Showing a new target replaces what it shows.
// Its header carries a close button and a "solo" button; where it sits in the
// grid, and whether it is folded into a tab, is set from outside (`place`).
//
// A refresh redraws the header and leaves the body alone unless what it shows
// changed (its signature); when it does change, the body is redrawn in place
// and keeps the reader's scroll. A folded viewer is still refreshed and gets
// its scroll back when it unfolds. File content is fetched once per version.

import { h, replaceContent, stageLabel } from "../helpers.js";
import { keepScroll } from "../scroll.js";
import { fileView } from "./file_view.js";
import { keyOf, resolveTarget } from "./model.js";
import { panelHead, statusPill } from "./parts.js";
import { resultView } from "./result_view.js";

const NOTHING_SHOWN = "Elegí un resultado, una decisión o un archivo de la lista.";

function stageView({ target, stageData }) {
  const status = stageData?.summary?.status ?? "pending";
  const count = stageData?.results.length ?? 0;
  return {
    kind: "Etapa",
    title: stageLabel(target.stage),
    sub: null,
    aside: statusPill(status),
    signature: `${status}|${count}`,
    fit: false,
    body: () => h("p", { class: "muted" },
      count ? "Elegí un resultado de la lista." : "Esta etapa todavía no tiene resultados."),
  };
}

function control(action, label, text, onClick) {
  const button = h("button", {
    type: "button",
    class: "viewer-control",
    title: label,
    "aria-label": label,
    "data-viewer-action": action,
  }, text);
  button.addEventListener("click", () => onClick());
  return button;
}

/**
 * `options` may carry `onOpen(target, { side })` (a link inside the viewer
 * was followed, beside it or not), `onClose()` and `onSolo()` (its buttons),
 * the renderer `registry` and `context`, and a `contentCache` (a Map) to
 * share between viewers.
 */
export function createViewer({
  onOpen = () => {}, onClose = () => {}, onSolo = () => {}, registry, context, contentCache = new Map(),
} = {}) {
  const title = h("div", { class: "viewer-title" });
  const soloButton = control("solo", "Dejar solo este visor", "⤢", onSolo);
  const head = h("div", { class: "viewer-head" }, title,
    h("div", { class: "viewer-controls" }, soloButton, control("close", "Cerrar este visor", "✕", onClose)));
  const body = h("div", { class: "viewer-body", tabindex: "0" });
  const element = h("section", { class: "panel viewer", "aria-label": "Visor" }, head, body);
  let target = null;
  let signature = null;
  let folded = false;
  let foldedScroll = { top: 0, left: 0 };

  function contentFor(data, fetches) {
    const resolved = resolveTarget(data, target);
    if (target.kind === "result") return resultView(resolved, { onOpen });
    if (target.kind === "file") {
      return fileView(resolved, { onOpen, registry, context, contentCache, onFetch: (p) => fetches.push(p) });
    }
    return stageView(resolved);
  }

  function update(data) {
    if (!target) {
      title.replaceChildren();
      replaceContent(body, h("p", { class: "viewer-empty muted" }, NOTHING_SHOWN));
      signature = null;
      return;
    }
    const fetches = [];
    const content = contentFor(data, fetches);
    replaceContent(title, panelHead({ kind: content.kind, title: content.title, sub: content.sub, aside: content.aside }));
    if (content.signature === signature) return;
    signature = content.signature;
    body.setAttribute("class", content.fit ? "viewer-body viewer-body-fit" : "viewer-body");
    keepScroll(body, () => replaceContent(body, content.body()), fetches);
  }

  return {
    element,
    getTarget: () => target,
    /** Show `next` (replacing what is shown) with `data`; showing the same target again only refreshes it. */
    show(next, data) {
      if (keyOf(next) !== keyOf(target)) {
        target = next;
        signature = null;
        element.setAttribute("data-viewer-key", keyOf(next) ?? "");
        body.replaceChildren();
        body.scrollTop = 0;
      }
      update(data);
    },
    update,
    /**
     * Put the viewer in grid place `slot` (0 is the big one), or fold it into
     * a tab with -1. `focused` marks it with the accent; `canSolo` says
     * whether "solo" has anything to fold.
     */
    place(slot, { focused = false, canSolo = false } = {}) {
      const fold = slot < 0;
      if (fold && !folded) foldedScroll = { top: body.scrollTop, left: body.scrollLeft };
      element.hidden = fold;
      if (!fold && folded) {
        body.scrollTop = foldedScroll.top;
        body.scrollLeft = foldedScroll.left;
      }
      folded = fold;
      element.setAttribute("data-slot", String(slot));
      element.style.order = String(Math.max(slot, 0));
      element.setAttribute("class", `panel viewer${focused && !fold ? " viewer-focused" : ""}`);
      soloButton.disabled = !canSolo;
    },
  };
}
