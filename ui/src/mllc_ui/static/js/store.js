// State store with fingerprint polling.
//
// Every interval it asks the cheap sequence endpoint for the fingerprint, which
// covers the journal and the artifacts the page lists, and fetches the full
// state only when the fingerprint changed. While it stays the same nothing is
// fetched and nobody is notified, so nothing is redrawn. Views subscribe and
// get the whole store state; they never fetch on their own.
//
// State shape:
//   phase      "loading" | "ok" | "empty" | "error"
//   data       the last state payload received, or null
//   connected  false while the server cannot be reached or read
//   error      a message for the Data Scientist, or null
//   updatedAt  Date of the last successful refresh, or null

export const POLL_INTERVAL_MS = 2000;

export function createStore({
  fetchJson,
  intervalMs = POLL_INTERVAL_MS,
  setTimer = (fn, ms) => setTimeout(fn, ms),
  clearTimer = (id) => clearTimeout(id),
  isHidden = () => typeof document !== "undefined" && document.hidden,
  now = () => new Date(),
}) {
  let state = { phase: "loading", data: null, connected: true, error: null, updatedAt: null };
  let fingerprint = null;
  let timer = null;
  let running = false;
  let inFlight = null;
  const listeners = new Set();

  function set(patch) {
    state = { ...state, ...patch };
    for (const listener of [...listeners]) listener(state);
  }

  async function loadState() {
    const data = await fetchJson("api/state");
    fingerprint = data.fingerprint;
    set({ phase: data.status, data, connected: true, error: null, updatedAt: now() });
  }

  async function check() {
    try {
      if (fingerprint === null) {
        await loadState();
        return;
      }
      const seq = await fetchJson("api/seq");
      if (seq.fingerprint !== fingerprint) {
        await loadState();
      } else if (!state.connected) {
        set({ connected: true, error: null });
      }
    } catch (error) {
      const message = error?.message || "No se pudo conectar con el panel.";
      set({ connected: false, error: message, phase: state.data ? state.phase : "error" });
    }
  }

  /** One refresh now; concurrent calls share the same request. */
  function refresh() {
    if (!inFlight) inFlight = check().finally(() => { inFlight = null; });
    return inFlight;
  }

  async function tick() {
    if (!running) return;
    if (!isHidden()) await refresh();
    if (running) timer = setTimer(tick, intervalMs);
  }

  return {
    getState: () => state,
    subscribe(listener) {
      listeners.add(listener);
      listener(state);
      return () => listeners.delete(listener);
    },
    refresh,
    start() {
      if (running) return;
      running = true;
      tick();
    },
    stop() {
      running = false;
      if (timer !== null) clearTimer(timer);
      timer = null;
    },
  };
}
