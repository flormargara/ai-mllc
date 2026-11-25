// The dashboard: one screen of fixed panels. A top bar; the stages and
// Historia in a sidebar; a strip of KPIs; the list of what the chosen stage
// (or Historia) holds; and the viewers side by side (see `viewers.js`). The
// page does not scroll: only the list and the viewers do.
//
// A click in the list, the sidebar or the KPIs replaces what the focused
// viewer shows; Ctrl/Cmd+click or "abrir al lado" (⧉) opens another viewer.
// Choosing a stage opens its main result. A refresh redraws the panels and
// leaves every viewer on what it showed, with its scroll. The chosen stage and
// the open viewers are kept in the address (see `selection.js`), so a reload
// or a link brings them back.
//
// How many viewers fit follows the window width. When only one fits, the list
// folds behind "Mostrar lista" and the sidebar narrows to its status dots.

import { h, keepFocus, replaceContent } from "../helpers.js";
import { keepScroll } from "../scroll.js";
import { renderKpis } from "./kpis.js";
import { renderList } from "./list.js";
import { initialTarget, keyOf, resultTarget, targetForStage } from "./model.js";
import { panelHead } from "./parts.js";
import { renderSidebar } from "./sidebar.js";
import { renderStatus } from "./status.js";
import { renderTopbar } from "./topbar.js";
import { capacityFor } from "./tiling.js";
import { createViewers } from "./viewers.js";

/**
 * Mount the dashboard in `root`. `data` is the dashboard data (see `data.js`),
 * `selection` the chosen stage (see `selection.js`; none means Historia),
 * `viewer` the options for each viewer (see `viewer.js`), `win` the window
 * whose width sets how many viewers fit and `theme` the page's theme (see
 * `theme.js`), switched from the top bar.
 */
export function mountDashboard(root, { data, selection, viewer: viewerOptions = {}, win = globalThis.window, theme }) {
  const els = {
    top: h("header", { class: "topbar" }),
    side: h("nav", { class: "panel sidebar", "aria-label": "Etapas" }),
    kpis: h("section", { class: "kpis", "aria-label": "Resumen" }),
    listHead: h("div", { class: "list-head" }),
    listBody: h("div", { class: "list-body", tabindex: "-1" }),
  };
  const current = () => data.get();
  let listOpen = false;
  const viewers = createViewers({
    getData: current,
    capacity: capacityFor(win?.innerWidth ?? Infinity),
    viewer: viewerOptions,
    leading: listToggle,
    onChange: () => {
      selection.setViewers(viewers.layout());
      drawList(current());
    },
  });
  const shell = h("div", { class: "shell" },
    els.side,
    h("div", { class: "main" },
      els.kpis,
      h("div", { class: "work" },
        h("section", { class: "panel list", id: "dashboard-list", "aria-label": "Lista" }, els.listHead, els.listBody),
        viewers.element)));
  let started = false;
  let listShownFor;
  let choosing = false;

  const narrow = () => viewers.capacity() === 1;

  function frame() {
    shell.setAttribute("class", `shell${narrow() ? " shell-narrow" : ""}${narrow() && listOpen ? " list-open" : ""}`);
  }

  /** The "Mostrar lista" button, only when the list is folded away. */
  function listToggle() {
    if (!narrow()) return null;
    const button = h("button", {
      type: "button",
      class: `list-toggle${listOpen ? " list-toggle-on" : ""}`,
      "aria-expanded": listOpen ? "true" : "false",
      "aria-controls": "dashboard-list",
      "data-list-toggle": "",
    }, listOpen ? "Ocultar lista" : "Mostrar lista");
    button.addEventListener("click", () => {
      listOpen = !listOpen;
      frame();
      button.setAttribute("aria-expanded", listOpen ? "true" : "false");
      button.setAttribute("class", `list-toggle${listOpen ? " list-toggle-on" : ""}`);
      button.replaceChildren(document.createTextNode(listOpen ? "Ocultar lista" : "Mostrar lista"));
    });
    return button;
  }

  function open(target, options) {
    viewers.open(target, options);
  }

  /** Choose `stage` without letting the selection open anything itself. */
  function choose(stage) {
    if (selection.get() === stage) return;
    choosing = true;
    try {
      selection.select(stage);
    } finally {
      choosing = false;
    }
  }

  /** Choose `stage` and open its main result, also when it was already chosen. */
  function chooseStage(stage, options) {
    choose(stage);
    open(targetForStage(current(), stage), options);
  }

  function openBlocker(blocker, options) {
    choose(blocker.stage);
    open(resultTarget(blocker.stage, blocker.result_id), options);
  }

  function drawList(d) {
    if (!started) return;
    const chosen = selection.get();
    const content = renderList(d, {
      selected: chosen,
      activeKey: keyOf(viewers.focused()),
      openKeys: viewers.visibleKeys(),
      onOpen: open,
    });
    replaceContent(els.listHead, panelHead(content));
    const sameList = listShownFor === chosen;
    keepFocus(els.listBody, () => {
      if (sameList) keepScroll(els.listBody, () => replaceContent(els.listBody, content.body));
      else {
        replaceContent(els.listBody, content.body);
        els.listBody.scrollTop = 0;
      }
    });
    listShownFor = chosen;
  }

  function drawTop(d) {
    keepFocus(els.top, () => replaceContent(els.top, renderTopbar(d, { theme })));
  }

  function draw(d) {
    drawTop(d);
    keepFocus(els.side, () => replaceContent(els.side, renderSidebar(d, {
      selected: selection.get(),
      onStage: chooseStage,
      onHistory: () => selection.clear(),
    })));
    keepFocus(els.kpis, () => replaceContent(els.kpis, renderKpis(d, { onStage: chooseStage, onBlocker: openBlocker })));
    drawList(d);
  }

  data.subscribe((d) => {
    if (d.phase !== "ok") {
      // Nothing to draw (no initiative, or it cannot be read): say so, and
      // start over when it can be read again. Open viewers stay open.
      started = false;
      listShownFor = undefined;
      replaceContent(root, h("div", { class: "status" }, renderStatus(d)));
      return;
    }
    if (!started) {
      started = true;
      frame();
      replaceContent(root, els.top, shell);
      if (viewers.focused()) viewers.update(d);
      const kept = selection.takeRestored();
      if (kept) viewers.restore(kept);
      else open(initialTarget(d, selection.get()));
    } else {
      viewers.update(d);
    }
    draw(d);
  });

  theme?.subscribe(() => {
    if (started) drawTop(current());
  });

  // A link can name viewers to bring back (see `selection.js`); otherwise a
  // newly chosen stage opens its main result.
  let seenStage = selection.get();
  selection.subscribe((stage) => {
    const changed = stage !== seenStage;
    seenStage = stage;
    if (!started) return;
    const kept = selection.takeRestored();
    if (kept) viewers.restore(kept);
    else if (stage && changed && !choosing) open(targetForStage(current(), stage));
    draw(current());
  });

  win?.addEventListener?.("resize", () => {
    viewers.setCapacity(capacityFor(win.innerWidth));
    frame();
  });
}
