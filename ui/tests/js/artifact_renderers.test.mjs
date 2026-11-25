import assert from "node:assert/strict";
import { before, test } from "node:test";

import { container, installFakeDom } from "./fake_dom.mjs";

let registry;

before(async () => {
  installFakeDom();
  registry = await import("../../src/mllc_ui/static/js/artifact_renderers.js");
});

function artifact(overrides = {}) {
  return {
    path: "mllc-artifacts/intake/brief.md",
    name: "brief.md",
    label: null,
    extension: ".md",
    origin: "referenced",
    state: "found",
    result_id: "result_aaaaaaaaaaaa",
    selection: "vigente",
    servable: true,
    content_url: "api/artifact-content/intake?path=x",
    size: 120,
    modified_at: "2025-03-01T10:00:00+00:00",
    ...overrides,
  };
}

// -- renderer registry --------------------------------------------------

test("without a registered renderer every artifact gets the name-and-path renderer", () => {
  const reg = registry.createRendererRegistry();
  const chosen = reg.resolve(artifact());
  assert.equal(chosen.isDefault, true);
  const root = container([].concat(chosen.render(artifact(), {})));
  assert.match(root.textContent, /mllc-artifacts\/intake\/brief\.md/);
});

test("a renderer registered for an extension is chosen for a found, servable artifact of that type", () => {
  const reg = registry.createRendererRegistry();
  const render = () => null;
  reg.register([".md", ".txt"], render);
  assert.equal(reg.resolve(artifact({ extension: ".md" })).render, render);
  assert.equal(reg.resolve(artifact({ extension: ".txt" })).render, render);
  assert.equal(reg.resolve(artifact({ extension: ".md" })).isDefault, false);
  assert.equal(reg.resolve(artifact({ extension: ".csv" })).isDefault, true);
});

test("extensions are matched without regard to case and a later registration replaces an earlier one", () => {
  const reg = registry.createRendererRegistry();
  const first = () => null;
  const second = () => null;
  reg.register([".MD"], first);
  reg.register([".md"], second);
  assert.equal(reg.resolve(artifact({ extension: ".md" })).render, second);
  assert.equal(reg.resolve(artifact({ extension: ".MD" })).render, second);
});

test("a registered renderer never receives a missing, rejected or non-servable artifact", () => {
  const reg = registry.createRendererRegistry();
  reg.register([".md", ".ipynb"], () => null);
  for (const odd of [
    artifact({ state: "missing", servable: false, content_url: null }),
    artifact({ state: "rejected", servable: false, content_url: null }),
    artifact({ extension: ".ipynb", servable: false, content_url: null }),
  ]) {
    assert.equal(reg.resolve(odd).isDefault, true);
  }
});

test("registering something that is not a renderer or has no extensions is refused", () => {
  const reg = registry.createRendererRegistry();
  assert.throws(() => reg.register([".md"], "nope"));
  assert.throws(() => reg.register([], () => null));
  assert.throws(() => reg.register("md", () => null));
});

test("the shared registry is exported together with a registerRenderer shortcut", () => {
  assert.equal(typeof registry.renderers.register, "function");
  assert.equal(typeof registry.registerRenderer, "function");
});
