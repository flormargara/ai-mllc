import assert from "node:assert/strict";
import { test } from "node:test";

import { createDashboardData } from "../../src/mllc_ui/static/js/dashboard/data.js";

const STAGES = ["intake", "understand", "observe", "features", "dataset", "model", "deploy"];

function stateData(fingerprint) {
  return {
    status: "ok",
    fingerprint,
    stages: STAGES.map((stage) => ({ stage, status: "pending", result_count: 0 })),
    blockers: [],
  };
}

function fakeStore(fingerprint = "3") {
  let state = { phase: "ok", data: stateData(fingerprint), connected: true, error: null };
  const listeners = new Set();
  return {
    getState: () => state,
    subscribe(fn) { listeners.add(fn); fn(state); return () => listeners.delete(fn); },
    set(patch) { state = { ...state, ...patch }; for (const fn of [...listeners]) fn(state); },
  };
}

/** A fetchJson that answers every address it knows, after `release()` when held. */
function fakeServer(marker = "a") {
  const calls = [];
  const held = [];
  let holding = false;
  let failing = false;
  const answer = (url) => {
    if (failing) throw new Error("Sin red.");
    if (url === "api/timeline") return { status: "ok", entries: [{ seq: 1, kind: "initiative_created", marker }] };
    const [, kind, stage] = url.split("/");
    if (kind === "stage") return { status: "ok", stage, results: [{ result_id: `r-${stage}`, marker }] };
    if (kind === "artifacts") return { status: "ok", stage, truncated: false, artifacts: [{ path: `${stage}.md`, marker }] };
    throw new Error(`unexpected ${url}`);
  };
  const fetchJson = (url) => {
    calls.push(url);
    if (!holding) return Promise.resolve().then(() => answer(url));
    return new Promise((resolve, reject) => held.push(() => {
      try { resolve(answer(url)); } catch (error) { reject(error); }
    }));
  };
  return {
    fetchJson,
    calls,
    setMarker(m) { marker = m; },
    hold() { holding = true; },
    /** Answer the held requests; with `from`, only those made from that position on. */
    release(from = 0) {
      if (from === 0) holding = false;
      for (const go of held.splice(from)) go();
    },
    fail(on = true) { failing = on; },
  };
}

const flush = () => new Promise((resolve) => setImmediate(resolve));

test("an initiative loads every stage's results and files and the journal, once", async () => {
  const server = fakeServer();
  const data = createDashboardData({ store: fakeStore(), fetchJson: server.fetchJson });
  await flush();
  const view = data.get();
  assert.equal(view.phase, "ok");
  assert.deepEqual(Object.keys(view.stages), STAGES);
  assert.equal(view.stages.model.results[0].result_id, "r-model");
  assert.equal(view.stages.model.artifacts[0].path, "model.md");
  assert.equal(view.stages.model.summary.stage, "model");
  assert.equal(view.timeline.length, 1);
  assert.equal(view.state.fingerprint, "3");
  assert.equal(server.calls.length, 15);
  assert.ok(server.calls.includes("api/stage/deploy"));
  assert.ok(server.calls.includes("api/artifacts/intake"));
  assert.ok(server.calls.includes("api/timeline"));
});

test("an unchanged fingerprint fetches nothing more", async () => {
  const server = fakeServer();
  const store = fakeStore("3");
  createDashboardData({ store, fetchJson: server.fetchJson });
  await flush();
  store.set({ connected: true });
  store.set({ data: stateData("3") });
  await flush();
  assert.equal(server.calls.length, 15);
});

test("a new fingerprint reloads without blanking what is already shown", async () => {
  const server = fakeServer("old");
  const store = fakeStore("3");
  const data = createDashboardData({ store, fetchJson: server.fetchJson });
  await flush();
  server.hold();
  server.setMarker("new");
  store.set({ data: stateData("4") });
  assert.equal(data.get().phase, "ok");
  assert.equal(data.get().stages.model.results[0].marker, "old");
  server.release();
  await flush();
  assert.equal(data.get().stages.model.results[0].marker, "new");
  assert.equal(data.get().state.fingerprint, "4");
});

test("an answer overtaken by a newer fingerprint is dropped", async () => {
  const server = fakeServer();
  const store = fakeStore("3");
  server.hold();
  const data = createDashboardData({ store, fetchJson: server.fetchJson });
  store.set({ data: stateData("4") });
  // The answers for fingerprint 4 arrive first, those for fingerprint 3 after them.
  server.setMarker("second");
  server.release(15);
  await flush();
  server.setMarker("first");
  server.release();
  await flush();
  assert.equal(data.get().state.fingerprint, "4");
  assert.equal(data.get().stages.model.results[0].marker, "second");
});

test("a failed load keeps what is shown, says so and retries on the next change", async () => {
  const server = fakeServer("old");
  const store = fakeStore("3");
  const data = createDashboardData({ store, fetchJson: server.fetchJson });
  await flush();
  server.fail();
  store.set({ data: stateData("4") });
  await flush();
  assert.equal(data.get().phase, "ok");
  assert.equal(data.get().stages.model.results[0].marker, "old");
  assert.equal(data.get().error, "Sin red.");
  server.fail(false);
  server.setMarker("new");
  store.set({ data: stateData("4") });
  await flush();
  assert.equal(data.get().stages.model.results[0].marker, "new");
  assert.equal(data.get().error, null);
});

test("a first load that fails is an error the Data Scientist can read", async () => {
  const server = fakeServer();
  server.fail();
  const data = createDashboardData({ store: fakeStore(), fetchJson: server.fetchJson });
  await flush();
  assert.equal(data.get().phase, "error");
  assert.equal(data.get().error, "Sin red.");
});

test("without an initiative nothing is fetched and the phase follows the store", async () => {
  const server = fakeServer();
  const store = fakeStore();
  store.set({ phase: "empty", data: { status: "empty", fingerprint: "0" } });
  const data = createDashboardData({ store, fetchJson: server.fetchJson });
  await flush();
  assert.equal(data.get().phase, "empty");
  assert.deepEqual(server.calls, []);
});

test("a lost connection is passed on and the last data stays", async () => {
  const server = fakeServer();
  const store = fakeStore();
  const data = createDashboardData({ store, fetchJson: server.fetchJson });
  await flush();
  store.set({ connected: false, error: "Sin conexión." });
  assert.equal(data.get().connected, false);
  assert.equal(data.get().phase, "ok");
  assert.equal(data.get().stages.model.results.length, 1);
});
