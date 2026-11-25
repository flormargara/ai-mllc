import assert from "node:assert/strict";
import { test } from "node:test";

import { readAddress, writeAddress } from "../../src/mllc_ui/static/js/dashboard/address.js";

test("the chosen stage, the visible viewers in order, the tabs and the focus are written to the hash", () => {
  const hash = writeAddress({
    stage: "model",
    viewers: {
      visible: ["result|model|r-1", "file|model|mllc-artifacts/model/notas.md"],
      folded: ["stage|deploy|"],
      focus: "file|model|mllc-artifacts/model/notas.md",
    },
  });
  assert.equal(hash, "#etapa=model&v=result|model|r-1&v=file|model|mllc-artifacts/model/notas.md&t=stage|deploy|&f=1");
});

test("reading a written hash gives back the stage and the viewers", () => {
  assert.deepEqual(
    readAddress("#etapa=model&v=result|model|r-1&v=file|model|mllc-artifacts/model/notas.md&t=stage|deploy|&f=1"),
    {
      stage: "model",
      viewers: {
        visible: ["result|model|r-1", "file|model|mllc-artifacts/model/notas.md"],
        folded: ["stage|deploy|"],
        focus: "file|model|mllc-artifacts/model/notas.md",
      },
    },
  );
});

test("a file path with |, &, =, #, % or spaces survives the round trip", () => {
  const key = "file|features|mllc-artifacts/features/a|b&c=d#e%f g+h.md";
  const hash = writeAddress({ stage: "features", viewers: { visible: [key], folded: [], focus: key } });
  assert.equal(hash.indexOf("#", 1), -1);
  assert.equal(hash.split("&").length, 3);
  assert.deepEqual(readAddress(hash), { stage: "features", viewers: { visible: [key], folded: [], focus: key } });
});

test("an old link with only the stage names no viewers", () => {
  assert.deepEqual(readAddress("#etapa=features"), { stage: "features", viewers: null });
});

test("garbage in the hash is ignored", () => {
  for (const hash of ["", "#", "#%E0%A4%A", "#hola", "#etapa", "#=&&=", "#etapa=nope", "#etapa=__proto__", "#f=0&t=stage|deploy|"]) {
    assert.deepEqual(readAddress(hash), { stage: null, viewers: null }, hash);
  }
});

test("viewers that name no valid target are dropped, and so are repeated ones and a bad focus", () => {
  const read = readAddress([
    "#etapa=model",
    "v=result|model|r-1",
    "v=result|nope|r-2", "v=bogus|model|r-3", "v=result|model|", "v=stage|model|extra", "v=%E0%A4%A", "v=result",
    "v=result|model|r-1",
    "t=file|model|a.md", "t=result|model|r-1", "t=file|model|a.md", "t=file|__proto__|b.md",
    "f=7",
  ].join("&"));
  assert.deepEqual(read, {
    stage: "model",
    viewers: { visible: ["result|model|r-1"], folded: ["file|model|a.md"], focus: "result|model|r-1" },
  });
});

test("a hash whose viewers are all invalid names no viewers but keeps the stage", () => {
  assert.deepEqual(readAddress("#etapa=dataset&v=nada&f=0"), { stage: "dataset", viewers: null });
});

test("the focus is read as the index of a visible viewer", () => {
  const hash = "#v=stage|intake|&v=stage|model|&f=";
  for (const [f, focus] of [["1", "stage|model|"], ["0", "stage|intake|"], ["-1", "stage|intake|"], ["1.5", "stage|intake|"], ["x", "stage|intake|"]]) {
    assert.equal(readAddress(`${hash}${f}`).viewers.focus, focus, f);
  }
});

test("the focus names a viewer by its place in the link, even when viewers before it are dropped", () => {
  const A = "stage|intake|";
  const B = "stage|model|";
  assert.equal(readAddress(`#v=bogus&v=${A}&v=${B}&f=1`).viewers.focus, A);
  assert.equal(readAddress(`#v=%E0%A4%A&v=${A}&v=${B}&f=1`).viewers.focus, A);
  assert.equal(readAddress(`#v=${A}&v=${A}&v=${B}&f=2`).viewers.focus, B);
  assert.equal(readAddress(`#v=${A}&v=bogus&v=${B}&f=1`).viewers.focus, A, "an invalid focused viewer falls back to the first");
});

test("Historia with no viewers keeps nothing in the hash", () => {
  assert.equal(writeAddress({ stage: null, viewers: null }), "");
  assert.equal(writeAddress({ stage: null, viewers: { visible: [], folded: [], focus: null } }), "");
  assert.equal(writeAddress({ stage: "dataset" }), "#etapa=dataset");
});
