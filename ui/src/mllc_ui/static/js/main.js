// Entry point: applies the theme, creates the store, the dashboard data and
// the chosen stage, mounts the dashboard and starts polling. The renderer
// modules register themselves on import.

import { fetchJson } from "./helpers.js";
import { bindToLocation, createSelection } from "./selection.js";
import { createStore } from "./store.js";
import { createDashboardData } from "./dashboard/data.js";
import { mountDashboard } from "./dashboard/dashboard.js";
import { startTheme } from "./theme.js";
import "./markdown_renderer.js";
import "./renderers_files.js";

const theme = startTheme();
const store = createStore({ fetchJson });
const data = createDashboardData({ store, fetchJson });
const selection = createSelection();

bindToLocation(selection);
mountDashboard(document.getElementById("app"), { data, selection, theme });

document.addEventListener("visibilitychange", () => {
  if (!document.hidden) store.refresh();
});

store.start();
