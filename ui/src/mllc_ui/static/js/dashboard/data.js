// Everything the dashboard draws, read once per fingerprint.
//
// When the store reports a fingerprint it has not loaded yet, this asks for the
// results and the files of the seven stages and for the journal, and publishes
// them together. What is on screen stays until the fresh answer arrives, so a
// refresh never blanks the page; an answer overtaken by a newer one is dropped.
//
// View shape:
//   phase      "loading" | "ok" | "empty" | "error"
//   state      the store's last state payload, or null
//   stages     { <stage>: { summary, results, artifacts, truncated } }
//   timeline   the journal entries, oldest first
//   connected  false while the server cannot be reached or read
//   error      a message for the Data Scientist, or null

import { STAGE_LABELS } from "../helpers.js";

export const STAGES = Object.keys(STAGE_LABELS);

const LOAD_FAILED = "No se pudo leer el estado de la iniciativa.";

export function createDashboardData({ store, fetchJson }) {
  let view = { phase: "loading", state: null, stages: {}, timeline: [], connected: true, error: null };
  let loadedFingerprint = null;
  let requestId = 0;
  const listeners = new Set();

  function set(patch) {
    view = { ...view, ...patch };
    for (const listener of [...listeners]) listener(view);
  }

  async function load(state) {
    const id = ++requestId;
    try {
      const [perStage, timeline] = await Promise.all([
        Promise.all(STAGES.map((stage) => Promise.all([
          fetchJson(`api/stage/${stage}`),
          fetchJson(`api/artifacts/${stage}`),
        ]))),
        fetchJson("api/timeline"),
      ]);
      if (id !== requestId) return;
      const stages = {};
      STAGES.forEach((stage, index) => {
        const [results, artifacts] = perStage[index];
        stages[stage] = {
          summary: state.stages.find((s) => s.stage === stage) ?? { stage, status: "pending", result_count: 0 },
          results: results?.results ?? [],
          artifacts: artifacts?.artifacts ?? [],
          truncated: artifacts?.truncated === true,
        };
      });
      set({ phase: "ok", state, stages, timeline: timeline?.entries ?? [], error: null });
    } catch (error) {
      if (id !== requestId) return;
      loadedFingerprint = null; // the next change retries
      const message = error?.message || LOAD_FAILED;
      if (view.phase === "ok") set({ error: message });
      else set({ phase: "error", error: message });
    }
  }

  store.subscribe((state) => {
    if (state.phase !== "ok") {
      requestId += 1; // drop any answer still on its way
      loadedFingerprint = null;
      set({ phase: state.phase, state: null, stages: {}, timeline: [], connected: state.connected, error: state.error });
      return;
    }
    if (view.connected !== state.connected) set({ connected: state.connected });
    if (state.data.fingerprint === loadedFingerprint) return;
    loadedFingerprint = state.data.fingerprint;
    load(state.data);
  });

  return {
    get: () => view,
    subscribe(listener) {
      listeners.add(listener);
      listener(view);
      return () => listeners.delete(listener);
    },
  };
}
