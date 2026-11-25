import assert from "node:assert/strict";
import { test } from "node:test";

import { createStore } from "../../src/mllc_ui/static/js/store.js";

const okState = (fingerprint, extra = {}) => ({ status: "ok", fingerprint, last_seq: Number(fingerprint), ...extra });

/** A scripted server: answers /api/seq and /api/state from mutable values. */
function fakeServer(initial) {
  const server = { fingerprint: initial, calls: [], down: false };
  server.fetchJson = async (url) => {
    server.calls.push(url);
    if (server.down) throw new Error("sin red");
    if (url === "api/seq") return { fingerprint: server.fingerprint, last_seq: Number(server.fingerprint) };
    if (url === "api/state") return okState(server.fingerprint, { marker: `estado-${server.fingerprint}` });
    throw new Error(`unexpected ${url}`);
  };
  return server;
}

const newStore = (server) => createStore({ fetchJson: server.fetchJson, isHidden: () => false });

test("the first refresh loads the state and tells subscribers", async () => {
  const server = fakeServer("3");
  const store = newStore(server);
  const seen = [];
  store.subscribe((s) => seen.push(s.phase));
  await store.refresh();
  assert.deepEqual(seen, ["loading", "ok"]);
  assert.equal(store.getState().data.marker, "estado-3");
});

test("while nothing changes only the cheap sequence endpoint is polled", async () => {
  const server = fakeServer("3");
  const store = newStore(server);
  await store.refresh();
  await store.refresh();
  await store.refresh();
  assert.deepEqual(server.calls, ["api/state", "api/seq", "api/seq"]);
});

test("a new journal entry is reflected on the next poll without a reload", async () => {
  const server = fakeServer("3");
  const store = newStore(server);
  await store.refresh();
  server.fingerprint = "4";
  await store.refresh();
  assert.equal(store.getState().data.marker, "estado-4");
  assert.equal(store.getState().data.last_seq, 4);
});

test("an empty root becomes a tracked initiative when one appears", async () => {
  let fingerprint = "0";
  const fetchJson = async (url) => {
    if (url === "api/seq") return { fingerprint };
    return fingerprint === "0" ? { status: "empty", fingerprint } : okState(fingerprint);
  };
  const store = createStore({ fetchJson, isHidden: () => false });
  await store.refresh();
  assert.equal(store.getState().phase, "empty");
  fingerprint = "1";
  await store.refresh();
  assert.equal(store.getState().phase, "ok");
});

test("losing the server keeps the last state and recovers by itself", async () => {
  const server = fakeServer("3");
  const store = newStore(server);
  await store.refresh();
  server.down = true;
  await store.refresh();
  assert.equal(store.getState().connected, false);
  assert.equal(store.getState().phase, "ok");
  assert.equal(store.getState().data.marker, "estado-3");
  server.down = false;
  await store.refresh();
  assert.equal(store.getState().connected, true);
  assert.equal(store.getState().error, null);
});

test("a failure before any state is an error phase, retried later", async () => {
  const server = fakeServer("3");
  server.down = true;
  const store = newStore(server);
  await store.refresh();
  assert.equal(store.getState().phase, "error");
  server.down = false;
  await store.refresh();
  assert.equal(store.getState().phase, "ok");
});

test("the timer polls repeatedly until stopped and skips hidden tabs", async () => {
  const server = fakeServer("3");
  const timers = [];
  let hidden = false;
  const store = createStore({
    fetchJson: server.fetchJson,
    isHidden: () => hidden,
    setTimer: (fn) => (timers.push(fn), timers.length),
    clearTimer: () => {},
  });
  store.start();
  await new Promise((r) => setImmediate(r));
  assert.equal(server.calls.length, 1);
  hidden = true;
  await timers.shift()();
  assert.equal(server.calls.length, 1, "a hidden tab does not poll");
  hidden = false;
  await timers.shift()();
  assert.equal(server.calls.length, 2);
  store.stop();
  await timers.shift()?.();
  assert.equal(server.calls.length, 2);
});

test("while the fingerprint does not change nobody is notified and nothing is fetched twice", async () => {
  const server = fakeServer("3");
  const store = newStore(server);
  await store.refresh();
  const seen = [];
  store.subscribe((s) => seen.push(s));
  seen.length = 0; // the immediate call on subscribe
  await store.refresh();
  await store.refresh();
  assert.equal(seen.length, 0);
  assert.deepEqual(server.calls, ["api/state", "api/seq", "api/seq"]);
});

test("a changed artifact behind the same journal sequence refetches the state once", async () => {
  const server = fakeServer("3-aaa");
  const store = newStore(server);
  await store.refresh();
  const seen = [];
  store.subscribe((s) => seen.push(s.data.fingerprint));
  seen.length = 0;
  server.fingerprint = "3-bbb";
  await store.refresh();
  await store.refresh();
  assert.deepEqual(seen, ["3-bbb"]);
  assert.deepEqual(server.calls, ["api/state", "api/seq", "api/state", "api/seq"]);
});

test("a state read while the fingerprint moved is taken as the latest, and the next poll catches up once", async () => {
  let current = "3-aaa";
  const calls = [];
  const fetchJson = async (url) => {
    calls.push(url);
    if (url === "api/seq") return { fingerprint: current };
    const answer = okState(current);
    answer.fingerprint = current;
    if (current === "3-bbb") current = "3-ccc"; // moved while the state was being read
    return answer;
  };
  const store = createStore({ fetchJson, isHidden: () => false });
  await store.refresh();
  current = "3-bbb";
  await store.refresh();
  assert.equal(store.getState().data.fingerprint, "3-bbb");
  await store.refresh();
  assert.equal(store.getState().data.fingerprint, "3-ccc");
  await store.refresh();
  assert.equal(calls.filter((u) => u === "api/state").length, 3);
});
