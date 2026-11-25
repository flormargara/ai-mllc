// The top bar: the initiative, the current path, whether the panel is live and
// the theme toggle.

import { h, stageLabel } from "../helpers.js";

/** The button that switches `theme` (see `theme.js`) to the other one. */
function themeToggle(theme) {
  const toDark = theme.get() !== "dark";
  const name = toDark ? "Cambiar a tema oscuro" : "Cambiar a tema claro";
  const button = h("button", {
    type: "button", class: "theme-toggle", "data-focus-key": "theme", "aria-label": name, title: name,
  }, h("span", { "aria-hidden": "true" }, toDark ? "☾" : "☀"));
  button.addEventListener("click", () => theme.toggle());
  return button;
}

/** The bar for `data` (see `data.js`), with a toggle for `theme` if given. */
export function renderTopbar(data, { theme } = {}) {
  const path = data.state.stages.filter((s) => s.on_path).map((s) => stageLabel(s.stage));
  const live = data.connected
    ? h("span", { class: "live", role: "status" }, "En vivo")
    : h("span", { class: "live live-off", role: "status" }, "Sin conexión, reintentando");
  return [
    h("span", { class: "brand" }, h("span", { class: "brand-mark", "aria-hidden": "true" }, "M"), "MLLC"),
    h("span", { class: "top-separator", "aria-hidden": "true" }),
    h("h1", { class: "top-title" }, "Panel de seguimiento"),
    h("code", { class: "top-initiative", title: "Iniciativa" }, data.state.initiative_id ?? ""),
    h("span", { class: "top-path", title: "Camino vigente" },
      path.length ? `Camino vigente: ${path.join(" → ")}` : "Sin camino vigente todavía"),
    h("span", { class: "spacer" }),
    data.connected && data.error
      ? h("span", { class: "top-warning", role: "alert" }, `No se pudo actualizar: ${data.error}`)
      : null,
    live,
    theme ? themeToggle(theme) : null,
  ];
}
