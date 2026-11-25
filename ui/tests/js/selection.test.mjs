import assert from "node:assert/strict";
import { test } from "node:test";

import { bindToLocation, createSelection } from "../../src/mllc_ui/static/js/selection.js";

test("nothing is selected until a stage is chosen", () => {
  assert.equal(createSelection().get(), null);
});

test("selecting a stage notifies subscribers, who also get the current value at once", () => {
  const selection = createSelection();
  const seen = [];
  selection.subscribe((stage) => seen.push(stage));
  selection.select("model");
  selection.select("model");
  selection.select("intake");
  assert.deepEqual(seen, [null, "model", "intake"]);
  assert.equal(selection.get(), "intake");
});

test("a name that is not a stage is ignored", () => {
  const selection = createSelection();
  selection.select("model");
  selection.select("nope");
  selection.select("__proto__");
  assert.equal(selection.get(), "model");
});

test("clearing closes the panel", () => {
  const selection = createSelection();
  selection.select("model");
  selection.clear();
  assert.equal(selection.get(), null);
});

function fakeWindow(hash = "") {
  const listeners = {};
  return {
    location: { hash },
    history: { replaceState: () => {} },
    addEventListener: (type, fn) => { listeners[type] = fn; },
    fire: (type) => listeners[type]?.(),
  };
}

test("the stage in the address is selected on load and follows later changes", () => {
  const win = fakeWindow("#etapa=features");
  const selection = createSelection();
  bindToLocation(selection, win);
  assert.equal(selection.get(), "features");
  win.location.hash = "#etapa=model";
  win.fire("hashchange");
  assert.equal(selection.get(), "model");
  win.location.hash = "";
  win.fire("hashchange");
  assert.equal(selection.get(), null);
});

test("choosing a stage writes it to the address so the view can be shared", () => {
  const win = fakeWindow();
  const written = [];
  win.history.replaceState = (_s, _t, url) => written.push(url);
  const selection = createSelection();
  bindToLocation(selection, win);
  selection.select("dataset");
  assert.equal(written.at(-1), "#etapa=dataset");
});

test("a hash that names no stage selects nothing", () => {
  const win = fakeWindow("#etapa=nope");
  const selection = createSelection();
  bindToLocation(selection, win);
  assert.equal(selection.get(), null);
});

const KEPT = { visible: ["result|model|r-1", "file|model|a.md"], folded: ["stage|deploy|"], focus: "file|model|a.md" };
const KEPT_HASH = "#etapa=model&v=result|model|r-1&v=file|model|a.md&t=stage|deploy|&f=1";

test("the viewers in the address are kept on load, to be reopened once", () => {
  const win = fakeWindow(KEPT_HASH);
  const selection = createSelection();
  bindToLocation(selection, win);
  assert.equal(selection.get(), "model");
  assert.deepEqual(selection.viewers(), KEPT);
  assert.deepEqual(selection.takeRestored(), KEPT);
  assert.equal(selection.takeRestored(), null);
});

test("an address with no viewers leaves nothing to reopen", () => {
  const win = fakeWindow("#etapa=features");
  const selection = createSelection();
  bindToLocation(selection, win);
  assert.equal(selection.get(), "features");
  assert.equal(selection.takeRestored(), null);
});

test("the open viewers and the stage are written to the address, replacing the entry", () => {
  const win = fakeWindow();
  const written = [];
  win.history.replaceState = (_s, _t, url) => { written.push(url); win.location.hash = url.startsWith("#") ? url : ""; };
  win.history.pushState = () => assert.fail("no new history entry");
  const selection = createSelection();
  bindToLocation(selection, win);
  selection.setViewers({ visible: ["result|features|r-9"], folded: [], focus: "result|features|r-9" });
  assert.equal(written.at(-1), "#v=result|features|r-9&f=0");
  selection.select("model");
  selection.setViewers(KEPT);
  assert.equal(written.at(-1), KEPT_HASH);
  const count = written.length;
  selection.setViewers(KEPT);
  assert.equal(written.length, count, "an unchanged address is not written again");
});

test("going back to Historia with no viewers leaves the page address without a hash", () => {
  const win = fakeWindow("#etapa=model");
  win.location.pathname = "/proxy/8765/";
  win.location.search = "?x=1";
  const written = [];
  win.history.replaceState = (_s, _t, url) => written.push(url);
  const selection = createSelection();
  bindToLocation(selection, win);
  selection.clear();
  assert.equal(written.at(-1), "/proxy/8765/?x=1");
});

test("a new address with viewers is kept to be reopened and tells the subscribers, also for the same stage", () => {
  const win = fakeWindow("#etapa=model");
  const selection = createSelection();
  bindToLocation(selection, win);
  const seen = [];
  selection.subscribe((stage) => seen.push(stage));
  win.location.hash = KEPT_HASH;
  win.fire("hashchange");
  assert.deepEqual(seen, ["model", "model"]);
  assert.deepEqual(selection.takeRestored(), KEPT);
});

test("garbage in the address selects nothing and keeps no viewers", () => {
  const win = fakeWindow("#v=%E0%A4%A&etapa=__proto__&f=x&&&=");
  const selection = createSelection();
  bindToLocation(selection, win);
  assert.equal(selection.get(), null);
  assert.equal(selection.viewers(), null);
  assert.equal(selection.takeRestored(), null);
});
