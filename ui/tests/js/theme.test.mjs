import assert from "node:assert/strict";
import { before, test } from "node:test";

import { container, installFakeDom } from "./fake_dom.mjs";
import { createTheme } from "../../src/mllc_ui/static/js/theme.js";

let topbar;

before(async () => {
  installFakeDom();
  topbar = await import("../../src/mllc_ui/static/js/dashboard/topbar.js");
});

/** A stand-in for `matchMedia("(prefers-color-scheme: dark)")` the test can flip. */
function systemPreference(dark) {
  const listeners = [];
  return {
    matches: dark,
    addEventListener: (type, fn) => type === "change" && listeners.push(fn),
    removeEventListener: (type, fn) => type === "change" && listeners.splice(listeners.indexOf(fn), 1),
    change(next) {
      this.matches = next;
      for (const fn of [...listeners]) fn({ matches: next });
    },
    listening: () => listeners.length,
  };
}

/** A stand-in for `localStorage`. */
function memoryStorage(initial = {}) {
  const items = { ...initial };
  return {
    items,
    getItem: (key) => (key in items ? items[key] : null),
    setItem: (key, value) => { items[key] = String(value); },
  };
}

const brokenStorage = {
  getItem() { throw new Error("SecurityError"); },
  setItem() { throw new Error("QuotaExceededError"); },
};

/** The page's root element: only its `data-theme` attribute matters. */
function pageRoot() {
  const attributes = {};
  return { attributes, setAttribute: (name, value) => { attributes[name] = value; } };
}

function setup({ dark = false, stored, storage } = {}) {
  const media = systemPreference(dark);
  const store = storage ?? memoryStorage(stored ? { "mllc-ui-theme": stored } : {});
  const root = pageRoot();
  const theme = createTheme({ storage: store, media, root });
  return { theme, media, storage: store, root };
}

test("without a stored choice the page follows the system preference", () => {
  assert.equal(setup({ dark: true }).root.attributes["data-theme"], "dark");
  assert.equal(setup({ dark: false }).root.attributes["data-theme"], "light");
  assert.equal(setup({ dark: true }).theme.get(), "dark");
});

test("a stored choice wins over the system preference", () => {
  assert.equal(setup({ dark: true, stored: "light" }).root.attributes["data-theme"], "light");
  assert.equal(setup({ dark: false, stored: "dark" }).root.attributes["data-theme"], "dark");
});

test("a stored value that is not a theme is ignored", () => {
  assert.equal(setup({ dark: true, stored: "sepia" }).theme.get(), "dark");
});

test("toggling switches the theme, applies it and stores the choice", () => {
  const { theme, root, storage } = setup({ dark: false });
  theme.toggle();
  assert.equal(theme.get(), "dark");
  assert.equal(root.attributes["data-theme"], "dark");
  assert.equal(storage.items["mllc-ui-theme"], "dark");
  theme.toggle();
  assert.equal(root.attributes["data-theme"], "light");
  assert.equal(storage.items["mllc-ui-theme"], "light");
});

test("a later page with the same storage opens on the stored choice", () => {
  const first = setup({ dark: false });
  first.theme.toggle();
  const again = createTheme({ storage: first.storage, media: systemPreference(false), root: pageRoot() });
  assert.equal(again.get(), "dark");
});

test("without a stored choice the page follows a change of the system preference", () => {
  const { theme, media, root } = setup({ dark: false });
  const seen = [];
  theme.subscribe((value) => seen.push(value));
  media.change(true);
  assert.equal(root.attributes["data-theme"], "dark");
  media.change(false);
  assert.equal(root.attributes["data-theme"], "light");
  assert.deepEqual(seen, ["dark", "light"]);
});

test("with a stored choice a change of the system preference changes nothing", () => {
  const { theme, media, root } = setup({ dark: false, stored: "light" });
  const seen = [];
  theme.subscribe((value) => seen.push(value));
  media.change(true);
  assert.equal(root.attributes["data-theme"], "light");
  assert.deepEqual(seen, []);
});

test("toggling tells the subscribers the new theme", () => {
  const { theme } = setup({ dark: true });
  const seen = [];
  theme.subscribe((value) => seen.push(value));
  theme.toggle();
  assert.deepEqual(seen, ["light"]);
});

test("a storage that fails or is missing leaves the system preference and a working toggle", () => {
  for (const storage of [brokenStorage, null]) {
    const media = systemPreference(true);
    const root = pageRoot();
    const theme = createTheme({ storage, media, root });
    assert.equal(root.attributes["data-theme"], "dark");
    theme.toggle();
    assert.equal(root.attributes["data-theme"], "light");
    // The choice holds for this page even though it could not be stored.
    media.change(true);
    assert.equal(root.attributes["data-theme"], "light");
  }
});

test("without a system preference the page is light", () => {
  const root = pageRoot();
  createTheme({ storage: memoryStorage(), media: null, root });
  assert.equal(root.attributes["data-theme"], "light");
});

test("in the browser the theme reads the page's storage and system preference", async () => {
  const { startTheme } = await import("../../src/mllc_ui/static/js/theme.js");
  const root = pageRoot();
  const media = systemPreference(true);
  const win = {
    document: { documentElement: root },
    localStorage: memoryStorage(),
    matchMedia: (query) => (query === "(prefers-color-scheme: dark)" ? media : null),
  };
  const theme = startTheme(win);
  assert.equal(root.attributes["data-theme"], "dark");
  theme.toggle();
  assert.equal(win.localStorage.items["mllc-ui-theme"], "light");
});

test("in the browser a storage that cannot even be reached is tolerated", async () => {
  const { startTheme } = await import("../../src/mllc_ui/static/js/theme.js");
  const root = pageRoot();
  const win = {
    document: { documentElement: root },
    get localStorage() { throw new Error("SecurityError"); },
  };
  const theme = startTheme(win);
  assert.equal(root.attributes["data-theme"], "light");
  theme.toggle();
  assert.equal(root.attributes["data-theme"], "dark");
});

// -- the toggle in the top bar ---------------------------------------------------

const DATA = {
  phase: "ok", connected: true, error: null,
  state: { initiative_id: "initiative_1", stages: [{ stage: "intake", on_path: true }] },
};

const toggleIn = (nodes) => container(nodes).find((n) => n.tag === "button" && n.attributes["data-focus-key"] === "theme");

test("the top bar has a toggle named after the theme it switches to", () => {
  const light = setup({ dark: false }).theme;
  const [toLight] = toggleIn(topbar.renderTopbar(DATA, { theme: setup({ dark: true }).theme }));
  const [toDark] = toggleIn(topbar.renderTopbar(DATA, { theme: light }));
  assert.equal(toDark.attributes["aria-label"], "Cambiar a tema oscuro");
  assert.equal(toLight.attributes["aria-label"], "Cambiar a tema claro");
  assert.equal(toDark.attributes.type, "button");
});

test("clicking the toggle switches the theme", () => {
  const { theme, root } = setup({ dark: false });
  const [button] = toggleIn(topbar.renderTopbar(DATA, { theme }));
  button.dispatch("click");
  assert.equal(root.attributes["data-theme"], "dark");
});

test("without a theme the top bar has no toggle", () => {
  assert.equal(toggleIn(topbar.renderTopbar(DATA)).length, 0);
});
