// The page's theme, light or dark: the choice stored in the browser if there
// is one, else the system preference. The theme is written as `data-theme` on
// the page's root element; tokens.css gives the tokens their values for it.

export const THEMES = ["light", "dark"];
const STORAGE_KEY = "mllc-ui-theme";

/**
 * The theme for `root`. `storage` is like `localStorage`, `media` like
 * `matchMedia("(prefers-color-scheme: dark)")`.
 */
export function createTheme({ storage, media, root }) {
  const system = () => (media?.matches ? "dark" : "light");
  // The choice made on this page; it holds even where the storage fails.
  let chosen = null;
  const stored = () => {
    if (chosen) return chosen;
    let value = null;
    try {
      value = storage?.getItem(STORAGE_KEY) ?? null;
    } catch {
      value = null; // storage not available (private mode, blocked cookies)
    }
    return THEMES.includes(value) ? value : null;
  };
  const get = () => stored() ?? system();
  const listeners = new Set();

  function apply() {
    const value = get();
    root.setAttribute("data-theme", value);
    return value;
  }

  function changed() {
    const value = apply();
    for (const listener of [...listeners]) listener(value);
  }

  function toggle() {
    chosen = get() === "dark" ? "light" : "dark";
    try {
      storage?.setItem(STORAGE_KEY, chosen);
    } catch {
      // Not stored: the choice holds until the page is reloaded.
    }
    changed();
  }

  /** Call `listener(theme)` whenever the theme changes. Returns an unsubscribe function. */
  function subscribe(listener) {
    listeners.add(listener);
    return () => listeners.delete(listener);
  }

  media?.addEventListener?.("change", () => {
    if (!stored()) changed();
  });

  apply();
  return { get, toggle, subscribe };
}

/** The theme of the page in `win`: its storage, its system preference and its root element. */
export function startTheme(win = globalThis) {
  let storage = null;
  try {
    storage = win.localStorage ?? null;
  } catch {
    storage = null; // reaching the storage itself can fail
  }
  const media = win.matchMedia?.("(prefers-color-scheme: dark)") ?? null;
  return createTheme({ storage, media, root: win.document.documentElement });
}
