import assert from "node:assert/strict";
import { test } from "node:test";

import * as tiling from "../../src/mllc_ui/static/js/dashboard/tiling.js";

/** Open each key in turn with "abrir al lado". */
function sideBySide(capacity, ...keys) {
  return keys.reduce((state, key) => tiling.open(state, key, { side: true }), tiling.empty(capacity));
}

const layout = ({ visible, folded, focus }) => ({ visible, folded, focus });

test("opening something with no viewer open shows it and gives it the focus", () => {
  const state = tiling.open(tiling.empty(3), "a");
  assert.deepEqual(layout(state), { visible: ["a"], folded: [], focus: "a" });
});

test("a plain open of something new replaces what the focused viewer shows", () => {
  const state = tiling.open(sideBySide(3, "a", "b"), "c");
  assert.deepEqual(layout(state), { visible: ["a", "c"], folded: [], focus: "c" });
  assert.deepEqual(tiling.openKeys(state), ["a", "c"]);
});

test("abrir al lado inserts the new viewer right after the focused one", () => {
  let state = sideBySide(3, "a", "b");
  state = tiling.focus(state, "a");
  state = tiling.open(state, "c", { side: true });
  assert.deepEqual(layout(state), { visible: ["a", "c", "b"], folded: [], focus: "c" });
});

test("past the capacity the viewer focused longest ago folds into a tab, never the focused one", () => {
  // Four viewers side by side at 1800px: three visible, one tab.
  const state = sideBySide(3, "a", "b", "c", "d");
  assert.deepEqual(layout(state), { visible: ["b", "c", "d"], folded: ["a"], focus: "d" });
  // With room for one, the newcomer stays and the others fold, the latest folded first.
  assert.deepEqual(layout(sideBySide(1, "a", "b", "c")), { visible: ["c"], folded: ["b", "a"], focus: "c" });
});

test("opening something already visible only gives it the focus, with or without abrir al lado", () => {
  const start = sideBySide(3, "a", "b", "c");
  assert.deepEqual(layout(tiling.open(start, "a")), { visible: ["a", "b", "c"], folded: [], focus: "a" });
  assert.deepEqual(layout(tiling.open(start, "b", { side: true })), { visible: ["a", "b", "c"], folded: [], focus: "b" });
});

test("a plain open of a tab puts it in the focused viewer's place and folds that one", () => {
  const start = sideBySide(3, "a", "b", "c", "d"); // visible b c d, tab a, focus d
  const state = tiling.open(tiling.focus(start, "c"), "a");
  assert.deepEqual(layout(state), { visible: ["b", "a", "d"], folded: ["c"], focus: "a" });
});

test("abrir al lado on a tab adds it as visible and folds the one focused longest ago", () => {
  const start = sideBySide(3, "a", "b", "c", "d"); // visible b c d, tab a, focus d
  const state = tiling.open(start, "a", { side: true });
  assert.deepEqual(layout(state), { visible: ["c", "d", "a"], folded: ["b"], focus: "a" });
});

test("closing a viewer brings back the most recently folded tab and moves the focus to the visible one used last", () => {
  let state = sideBySide(2, "a", "b", "c", "d"); // visible c d, tabs b a, focus d
  state = tiling.focus(state, "c");
  state = tiling.focus(state, "d");
  state = tiling.close(state, "d");
  assert.deepEqual(layout(state), { visible: ["c", "b"], folded: ["a"], focus: "c" });
});

test("closing a tab or a viewer without the focus leaves the focus alone; closing the last one leaves none", () => {
  let state = sideBySide(2, "a", "b", "c"); // visible b c, tab a, focus c
  state = tiling.close(state, "a");
  assert.deepEqual(layout(state), { visible: ["b", "c"], folded: [], focus: "c" });
  state = tiling.close(state, "b");
  assert.deepEqual(layout(state), { visible: ["c"], folded: [], focus: "c" });
  state = tiling.close(state, "c");
  assert.deepEqual(layout(state), { visible: [], folded: [], focus: null });
  assert.deepEqual(layout(tiling.close(state, "nope")), { visible: [], folded: [], focus: null });
});

test("solo leaves one viewer alone and folds the others without closing them", () => {
  const state = tiling.solo(sideBySide(3, "a", "b", "c", "d"), "c"); // was: visible b c d, tab a
  assert.deepEqual(layout(state), { visible: ["c"], folded: ["b", "d", "a"], focus: "c" });
  assert.deepEqual(tiling.openKeys(state).sort(), ["a", "b", "c", "d"]);
});

test("a narrower window folds viewers and a wider one unfolds them, without closing any", () => {
  let state = sideBySide(3, "a", "b", "c"); // focus c
  state = tiling.withCapacity(state, 1);
  assert.deepEqual(layout(state), { visible: ["c"], folded: ["b", "a"], focus: "c" });
  state = tiling.withCapacity(state, 2);
  assert.deepEqual(layout(state), { visible: ["c", "b"], folded: ["a"], focus: "c" });
  state = tiling.withCapacity(state, 3);
  assert.deepEqual(layout(state), { visible: ["c", "b", "a"], folded: [], focus: "c" });
  assert.equal(state.capacity, 3);
});

test("a kept layout comes back as it was when it fits", () => {
  const state = tiling.restore(3, { visible: ["a", "b"], folded: ["c"], focus: "b" });
  assert.deepEqual(layout(state), { visible: ["a", "b"], folded: ["c"], focus: "b" });
  assert.equal(state.capacity, 3);
});

test("a kept layout fits the window: the focused viewer and the first ones stay, the rest fold first", () => {
  const kept = { visible: ["a", "b", "c"], folded: ["d"], focus: "b" };
  assert.deepEqual(layout(tiling.restore(2, kept)), { visible: ["a", "b"], folded: ["c", "d"], focus: "b" });
  assert.deepEqual(layout(tiling.restore(1, kept)), { visible: ["b"], folded: ["a", "c", "d"], focus: "b" });
  // Widening again brings them back in that order.
  assert.deepEqual(layout(tiling.withCapacity(tiling.restore(1, kept), 3)), { visible: ["b", "a", "c"], folded: ["d"], focus: "b" });
});

test("a kept layout with a focus that is not visible focuses the first viewer", () => {
  assert.deepEqual(layout(tiling.restore(3, { visible: ["a", "b"], folded: [], focus: "z" })),
    { visible: ["a", "b"], folded: [], focus: "a" });
});

test("the capacity follows the window width", () => {
  assert.equal(tiling.capacityFor(1800), 3);
  assert.equal(tiling.capacityFor(1601), 3);
  assert.equal(tiling.capacityFor(1600), 2);
  assert.equal(tiling.capacityFor(1300), 2);
  assert.equal(tiling.capacityFor(1100), 2);
  assert.equal(tiling.capacityFor(1099), 1);
  assert.equal(tiling.capacityFor(1000), 1);
});

test("the functions never change the state they are given", () => {
  const start = sideBySide(2, "a", "b", "c");
  const copy = structuredClone(start);
  tiling.open(start, "d");
  tiling.open(start, "a");
  tiling.close(start, "b");
  tiling.solo(start, "b");
  tiling.focus(start, "b");
  tiling.withCapacity(start, 3);
  assert.deepEqual(start, copy);
});
