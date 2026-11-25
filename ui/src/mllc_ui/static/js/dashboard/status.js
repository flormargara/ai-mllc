// What the page shows before there is an initiative to draw: loading, the
// empty state (no initiative yet) and a read failure.

import { h } from "../helpers.js";

/** The message for a dashboard `data` whose phase is not "ok". */
export function renderStatus(data) {
  if (data.phase === "empty") {
    return [h("div", { class: "panel status-card" },
      h("h2", {}, "Todavía no hay una iniciativa"),
      h("p", {}, "En esta raíz aún no se registró ninguna iniciativa de modelado."),
      h("p", { class: "muted" }, "Cuando empieces a trabajar desde tu harness, el estado aparecerá acá sin recargar la página."))];
  }
  if (data.phase === "error") {
    return [h("div", { class: "panel status-card status-error", role: "alert" },
      h("h2", {}, "No se pudo leer el estado"),
      h("p", {}, data.error ?? "Ocurrió un problema al leer la iniciativa."),
      h("p", { class: "muted" }, "El panel lo volverá a intentar solo."))];
  }
  return [h("p", { class: "panel status-card", role: "status" }, "Cargando el estado de la iniciativa…")];
}
