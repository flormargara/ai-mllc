import assert from "node:assert/strict";
import { test } from "node:test";

import { keepScroll } from "../../src/mllc_ui/static/js/scroll.js";

/** A scrolling box with a position and the listeners registered on it. */
function fakeBox(top = 0) {
  const box = { scrollTop: top, scrollLeft: 0, listeners: {}, writes: 0 };
  box.addEventListener = (type, listener) => { (box.listeners[type] ??= []).push(listener); };
  box.input = (type) => { for (const l of box.listeners[type] ?? []) l({}); };
  return box;
}

const settle = () => new Promise((r) => setImmediate(r));

test("the position is given back when redrawing moved it", () => {
  const box = fakeBox(420);
  keepScroll(box, () => { box.scrollTop = 0; });
  assert.equal(box.scrollTop, 420);
});

test("the position is given back again once late content has arrived", async () => {
  const box = fakeBox(420);
  let arrive;
  const late = new Promise((resolve) => { arrive = resolve; });
  keepScroll(box, () => {}, [late]);
  box.scrollTop = 0; // the box shrank while the content was empty
  arrive();
  await settle();
  assert.equal(box.scrollTop, 420);
});

test("a failed late fetch does not break it", async () => {
  const box = fakeBox(420);
  keepScroll(box, () => {}, [Promise.reject(new Error("sin red"))]);
  box.scrollTop = 0;
  await settle();
  assert.equal(box.scrollTop, 420);
});

test("a position the reader chose meanwhile is not overridden", async () => {
  const box = fakeBox(420);
  let arrive;
  const late = new Promise((resolve) => { arrive = resolve; });
  keepScroll(box, () => {}, [late]);
  box.input("wheel");
  box.scrollTop = 10;
  arrive();
  await settle();
  assert.equal(box.scrollTop, 10);
});

test("each box keeps its own position", () => {
  const list = fakeBox(50);
  const viewer = fakeBox(300);
  keepScroll(list, () => { list.scrollTop = 0; viewer.scrollTop = 0; });
  keepScroll(viewer, () => {});
  assert.equal(list.scrollTop, 50);
  assert.equal(viewer.scrollTop, 0);
});

test("without a box it just draws", () => {
  let drawn = 0;
  keepScroll(null, () => { drawn += 1; });
  assert.equal(drawn, 1);
});
