// Which stage is chosen in the dashboard (none means Historia) and which
// viewers are open. Kept in the address (see `dashboard/address.js`), so a
// link brings back the same view: `#etapa=<stage>` alone opens that stage.

import { STAGE_LABELS } from "./helpers.js";
import { readAddress, writeAddress } from "./dashboard/address.js";

function isStage(name) {
  return typeof name === "string" && Object.hasOwn(STAGE_LABELS, name);
}

export function createSelection() {
  let selected = null;
  let viewers = null; // { visible, folded, focus } of target keys, or null
  let pending = false; // `viewers` came from the address and are still to be reopened
  const listeners = new Set();
  const viewerListeners = new Set();

  function notify() {
    for (const listener of [...listeners]) listener(selected);
  }

  function set(stage) {
    if (stage === selected) return;
    selected = stage;
    notify();
  }

  return {
    get: () => selected,
    select(stage) {
      if (isStage(stage)) set(stage);
    },
    clear: () => set(null),
    subscribe(listener) {
      listeners.add(listener);
      listener(selected);
      return () => listeners.delete(listener);
    },
    /** The open viewers, or null when none are known. */
    viewers: () => viewers,
    /** The dashboard tells which viewers are open after every change. */
    setViewers(next) {
      viewers = next;
      pending = false;
      for (const listener of [...viewerListeners]) listener(viewers);
    },
    subscribeViewers(listener) {
      viewerListeners.add(listener);
      return () => viewerListeners.delete(listener);
    },
    /**
     * A link names `stage` (none means Historia) and, maybe, `named` viewers.
     * With viewers, they are kept until `takeRestored()` and the subscribers
     * are told even when the stage stays the same.
     */
    restore(stage, named = null) {
      const next = isStage(stage) ? stage : null;
      if (named) {
        viewers = named;
        pending = true;
      }
      if (next !== selected) set(next);
      else if (named) notify();
    },
    /** The viewers a link named, once; null when there are none to reopen. */
    takeRestored() {
      if (!pending) return null;
      pending = false;
      return viewers;
    },
  };
}

/** Keep the selection, the open viewers and the address in step, in both directions. */
export function bindToLocation(selection, win = window) {
  const fromAddress = () => {
    const { stage, viewers } = readAddress(win.location.hash);
    selection.restore(stage, viewers);
  };
  const toAddress = () => {
    const hash = writeAddress({ stage: selection.get(), viewers: selection.viewers() });
    if (win.location.hash === hash) return;
    const page = `${win.location.pathname ?? ""}${win.location.search ?? ""}`;
    win.history.replaceState(null, "", hash || page);
  };
  fromAddress();
  win.addEventListener("hashchange", fromAddress);
  selection.subscribe(toAddress);
  selection.subscribeViewers(toAddress);
}
