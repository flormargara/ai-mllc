// Shared helpers: element building, fetching and Spanish labels.
// Text is always inserted as text nodes, never as HTML.

export const STAGE_LABELS = {
  intake: "Intake",
  understand: "Understand",
  observe: "Observe",
  features: "Features",
  dataset: "Dataset",
  model: "Model",
  deploy: "Deploy",
};

export const STATUS_LABELS = {
  current: "Vigente",
  needs_review: "Requiere revisión",
  exploring: "En exploración",
  off_path: "Fuera del camino",
  pending: "Pendiente",
};

export function stageLabel(stage) {
  return STAGE_LABELS[stage] ?? stage;
}

/** Build an element: h("p", { class: "x" }, "texto", otherNode). */
export function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(props ?? {})) {
    if (value === false || value === null || value === undefined) continue;
    node.setAttribute(name, value === true ? "" : String(value));
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

/** Replace everything inside ``container`` with ``nodes``. */
export function replaceContent(container, ...nodes) {
  container.replaceChildren(...nodes.flat().filter(Boolean));
}

/** GET a JSON document; rejects with the server's message on a non-2xx answer. */
export async function fetchJson(url, fetchImpl = fetch) {
  const response = await fetchImpl(url, { headers: { Accept: "application/json" }, cache: "no-store" });
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  if (!response.ok) {
    throw new Error(payload?.message ?? `Respuesta inesperada (${response.status}).`);
  }
  return payload;
}

/** The message of a failed response: what the server says in its JSON body, else a generic one. */
async function failureMessage(response) {
  const generic = `Respuesta inesperada (${response.status}).`;
  try {
    return (await response.json())?.message ?? generic;
  } catch {
    return generic; // the body is not JSON
  }
}

/** GET a text document (an artifact's content); rejects with a message on a non-2xx answer. */
export async function fetchText(url, fetchImpl = fetch) {
  const response = await fetchImpl(url, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await failureMessage(response));
  }
  return response.text();
}

/**
 * GET a table's content (an artifact the server may have cut): the text and what
 * the server says about it. Rejects like `fetchText` on a non-2xx answer.
 */
export async function fetchPreview(url, fetchImpl = fetch) {
  const response = await fetchImpl(url, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await failureMessage(response));
  }
  const shown = Number.parseInt(response.headers.get("X-Mllc-Lines-Shown") ?? "", 10);
  return {
    text: await response.text(),
    truncated: response.headers.get("X-Mllc-Truncated") === "true",
    lines: Number.isFinite(shown) ? shown : 0,
  };
}

/** A short, readable form of a result id. */
export function shortId(id) {
  return String(id).length > 12 ? `${String(id).slice(0, 12)}…` : String(id);
}

export function formatDateTime(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso ?? "");
  return date.toLocaleString("es", { dateStyle: "medium", timeStyle: "short" });
}

/**
 * Run `draw` (which rebuilds the container's content) and, if a control marked
 * with `data-focus-key` had the keyboard focus, give it back to its rebuilt twin.
 */
export function keepFocus(container, draw) {
  const active = typeof document !== "undefined" ? document.activeElement : null;
  const key = active && container.contains?.(active) ? active.getAttribute?.("data-focus-key") : null;
  draw();
  if (!key) return;
  for (const control of container.querySelectorAll("[data-focus-key]")) {
    if (control.getAttribute("data-focus-key") === key) {
      control.focus();
      return;
    }
  }
}
