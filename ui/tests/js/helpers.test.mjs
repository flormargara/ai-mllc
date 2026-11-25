import assert from "node:assert/strict";
import { test } from "node:test";

import { fetchPreview, fetchText, keepFocus } from "../../src/mllc_ui/static/js/helpers.js";

/** A fake `fetch` answering one fixed response. */
function answer({ status, body, headers = {} }) {
  return async () => ({
    ok: status >= 200 && status < 300,
    status,
    headers: { get: (name) => headers[name] ?? null },
    json: async () => JSON.parse(body),
    text: async () => body,
  });
}

for (const [name, read] of [["fetchText", fetchText], ["fetchPreview", fetchPreview]]) {
  test(`${name} rejects with the message the server sends`, async () => {
    const fetchImpl = answer({ status: 413, body: JSON.stringify({ message: "El archivo es demasiado grande para mostrarlo." }) });
    await assert.rejects(read("api/artifact-content/intake?path=a", fetchImpl), {
      message: "El archivo es demasiado grande para mostrarlo.",
    });
  });

  test(`${name} rejects with a generic message when the body is not JSON`, async () => {
    const fetchImpl = answer({ status: 502, body: "<html>Bad gateway</html>" });
    await assert.rejects(read("api/artifact-content/intake?path=a", fetchImpl), {
      message: "Respuesta inesperada (502).",
    });
  });

  test(`${name} rejects with a generic message when the JSON has no message`, async () => {
    const fetchImpl = answer({ status: 500, body: "{}" });
    await assert.rejects(read("api/artifact-content/intake?path=a", fetchImpl), {
      message: "Respuesta inesperada (500).",
    });
  });
}

test("fetchText returns the text of a successful answer", async () => {
  assert.equal(await fetchText("x", answer({ status: 200, body: "hola" })), "hola");
});

test("fetchPreview returns the text and what the server says about it", async () => {
  const fetchImpl = answer({
    status: 200,
    body: "a,b\n1,2\n",
    headers: { "X-Mllc-Truncated": "true", "X-Mllc-Lines-Shown": "2" },
  });
  assert.deepEqual(await fetchPreview("x", fetchImpl), { text: "a,b\n1,2\n", truncated: true, lines: 2 });
});

test("a rebuild hands the keyboard focus back to the same control", () => {
  const control = (key) => ({ key, focused: false, getAttribute: () => key, focus() { this.focused = true; } });
  let controls = [control("stage:model")];
  const page = { contains: (el) => el === controls[0], querySelectorAll: () => controls };
  const previous = globalThis.document;
  globalThis.document = { activeElement: controls[0] };
  try {
    keepFocus(page, () => { controls = [control("stage:intake"), control("stage:model")]; });
    assert.deepEqual(controls.map((c) => c.focused), [false, true]);
    globalThis.document.activeElement = null;
    keepFocus(page, () => { controls = [control("stage:model")]; });
    assert.equal(controls[0].focused, false);
  } finally {
    globalThis.document = previous;
  }
});
