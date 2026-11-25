import assert from "node:assert/strict";
import { before, test } from "node:test";

import { installFakeDom } from "./fake_dom.mjs";

let dashboard, selectionModule, helpers, themeModule;

before(async () => {
  installFakeDom();
  dashboard = await import("../../src/mllc_ui/static/js/dashboard/dashboard.js");
  selectionModule = await import("../../src/mllc_ui/static/js/selection.js");
  helpers = await import("../../src/mllc_ui/static/js/helpers.js");
  themeModule = await import("../../src/mllc_ui/static/js/theme.js");
});

const STAGES = ["intake", "understand", "observe", "features", "dataset", "model", "deploy"];

function pendingInitiative() {
  const state = {
    initiative_id: "initiative_x",
    fingerprint: "1",
    stages: STAGES.map((stage) => ({
      stage, status: "pending", on_path: false, is_next: stage === "intake", result_count: 0, current_result_id: null,
    })),
    next_recommended_stage: "intake",
    blockers: [],
  };
  const stages = Object.fromEntries(STAGES.map((stage) => [stage, {
    summary: state.stages.find((s) => s.stage === stage), results: [], artifacts: [], truncated: false,
  }]));
  return { phase: "ok", state, stages, timeline: [], connected: true, error: null };
}

function staticData(view) {
  return { get: () => view, subscribe(fn) { fn(view); return () => {}; } };
}

function mountWithTheme() {
  const attributes = {};
  const theme = themeModule.createTheme({
    storage: null, media: { matches: false }, root: { setAttribute: (name, value) => { attributes[name] = value; } },
  });
  const root = helpers.h("div");
  dashboard.mountDashboard(root, {
    data: staticData(pendingInitiative()), selection: selectionModule.createSelection(), theme,
  });
  const toggle = () => root.find((n) => n.tag === "button" && n.attributes["data-focus-key"] === "theme")[0];
  return { toggle, attributes };
}

test("the dashboard's top bar carries the theme toggle and redraws it when the theme changes", () => {
  const { toggle, attributes } = mountWithTheme();
  assert.equal(toggle().attributes["aria-label"], "Cambiar a tema oscuro");
  toggle().dispatch("click");
  assert.equal(attributes["data-theme"], "dark");
  assert.equal(toggle().attributes["aria-label"], "Cambiar a tema claro");
});
