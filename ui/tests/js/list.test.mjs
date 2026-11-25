import assert from "node:assert/strict";
import { before, test } from "node:test";

import { container, installFakeDom } from "./fake_dom.mjs";

let list, model, h;

before(async () => {
  installFakeDom();
  list = await import("../../src/mllc_ui/static/js/dashboard/list.js");
  model = await import("../../src/mllc_ui/static/js/dashboard/model.js");
  ({ h } = await import("../../src/mllc_ui/static/js/helpers.js"));
});

const ENTRIES = [
  { seq: 1, kind: "initiative_created", recorded_at: "2025-03-01T10:00:00Z", stage: null, initiative_id: "init-1" },
  { seq: 2, kind: "result_recorded", recorded_at: "2025-03-01T10:05:00Z", stage: "intake", result_id: "res-intake", conclusion: "Predecir bajas." },
  { seq: 3, kind: "decision_recorded", recorded_at: "2025-03-01T10:06:00Z", stage: "intake", result_id: "res-intake", decision: "aceptar", decided_by: "data_scientist", rationale: "Alcance acordado." },
  { seq: 4, kind: "result_recorded", recorded_at: "2025-03-02T09:00:00Z", stage: "features", result_id: "res-feat", conclusion: "24 features." },
  { seq: 5, kind: "decision_recorded", recorded_at: "2025-03-02T09:01:00Z", stage: "features", result_id: "res-feat", decision: "aceptar", decided_by: "data_scientist", rationale: null },
  { seq: 6, kind: "rule_evaluation_recorded", recorded_at: "2025-03-03T08:00:00Z", stage: "features", result_id: "res-feat", rule_id: "features-as-of-sin-leakage", rule_version: 1, outcome: "no_cumple", effective_force: "bloqueante" },
];

function result(id, overrides = {}) {
  return {
    result_id: id, recorded_at: "2025-03-01T10:00:00Z", selection: "vigente", validity: "valido",
    depends_on: [], envelope: { conclusion: `Conclusión de ${id}.` }, decisions: [], rule_evaluations: [], ...overrides,
  };
}

function artifact(path, overrides = {}) {
  return {
    path, name: path.split("/").at(-1), label: null, extension: ".md", origin: "referenced", state: "found",
    result_id: "cur", selection: "vigente", servable: true, ...overrides,
  };
}

function data({ results = [], artifacts = [], truncated = false, timeline = ENTRIES } = {}) {
  return {
    phase: "ok",
    state: { stages: [{ stage: "model", status: "needs_review" }] },
    stages: { model: { summary: { stage: "model", status: "needs_review" }, results, artifacts, truncated } },
    timeline,
  };
}

/** The list for `options`, with its header and body in one container. */
function draw(d, options) {
  const out = list.renderList(d, options);
  return { ...out, root: container([h("span", {}, out.title), out.sub, out.aside, ...out.body].flat().filter(Boolean)) };
}

const rows = (root, attr) => root.find((n) => n.tag === "li" && attr in n.attributes);

// -- Historia ----------------------------------------------------------------

test("Historia lists the journal with the most recent entry first", () => {
  const { root, title } = draw(data(), { selected: null });
  assert.equal(title, "Historia");
  assert.deepEqual(rows(root, "data-seq").map((n) => n.attributes["data-seq"]), ["6", "5", "4", "3", "2", "1"]);
});

test("each entry says what happened, in which stage and when", () => {
  const { root } = draw(data(), { selected: null });
  const text = (seq) => rows(root, "data-seq").find((n) => n.attributes["data-seq"] === String(seq)).textContent;
  assert.match(text(1), /Iniciativa creada/);
  assert.match(text(2), /Resultado/);
  assert.match(text(2), /Predecir bajas\./);
  assert.match(text(2), /Intake/);
  assert.match(text(3), /aceptar/);
  assert.match(text(3), /Alcance acordado\./);
  assert.match(text(5), /sin justificación/);
  assert.match(text(6), /features-as-of-sin-leakage/);
  assert.match(text(6), /no_cumple/);
  assert.match(text(6), /2025/);
});

test("an entry about a result opens it; the initiative entry opens nothing", () => {
  const opened = [];
  const { root } = draw(data(), { selected: null, onOpen: (t) => opened.push(t) });
  const entry = (seq) => rows(root, "data-seq").find((n) => n.attributes["data-seq"] === String(seq));
  entry(5).find((n) => n.tag === "button")[0].dispatch("click", {});
  assert.deepEqual(opened, [model.resultTarget("features", "res-feat")]);
  assert.equal(entry(1).find((n) => n.tag === "button").length, 0);
});

test("an empty journal says so", () => {
  assert.match(draw(data({ timeline: [] }), { selected: null }).root.textContent, /Todavía no hay entradas/);
});

// -- a stage ---------------------------------------------------------------

function modelStage() {
  return data({
    results: [
      result("old", { selection: "sustituido", recorded_at: "2025-03-03T00:00:00Z", decisions: [{ decision: "sustituir", rationale: "", recorded_at: "2025-03-04T00:00:00Z" }] }),
      result("cur", { recorded_at: "2025-03-01T00:00:00Z", decisions: [{ decision: "aceptar", rationale: "Bien.", recorded_at: "2025-03-02T00:00:00Z" }] }),
    ],
    artifacts: [
      artifact("m/ref.md", { label: "Informe" }),
      artifact("m/falta.md", { state: "missing" }),
      artifact("../fuera.md", { state: "rejected" }),
      artifact("m/suelto.png", { origin: "unreferenced", result_id: null, selection: null, extension: ".png" }),
    ],
  });
}

test("a stage lists its results (current first), then its decisions, then its files", () => {
  const { root, title } = draw(modelStage(), { selected: "model" });
  assert.match(title, /Model/);
  const order = root.find((n) => n.tag === "h3").map((n) => n.textContent);
  assert.deepEqual(order.map((t) => t.split(" ")[0]), ["Resultados", "Decisiones", "Archivos"]);
  assert.deepEqual(rows(root, "data-result-id").map((n) => n.attributes["data-result-id"]), ["cur", "old"]);
  assert.match(rows(root, "data-result-id")[0].textContent, /Conclusión de cur\./);
  assert.match(rows(root, "data-result-id")[0].textContent, /Vigente/);
  assert.match(rows(root, "data-result-id")[1].textContent, /Sustituido/);
});

test("the files of a stage leave the unreferenced ones at the end, marked", () => {
  const { root } = draw(modelStage(), { selected: "model" });
  const files = rows(root, "data-artifact-path");
  assert.deepEqual(files.map((n) => n.attributes["data-artifact-path"]), ["m/ref.md", "m/falta.md", "../fuera.md", "m/suelto.png"]);
  assert.match(files[0].textContent, /Informe/);
  assert.match(files[0].textContent, /m\/ref\.md/);
  assert.doesNotMatch(files[0].textContent, /sin referenciar/);
  assert.match(files[1].textContent, /archivo no encontrado/);
  assert.match(files[2].textContent, /ruta no permitida/);
  assert.match(files[3].textContent, /sin referenciar/);
});

test("decisions of a stage name their result and say when there is no reason", () => {
  const { root } = draw(modelStage(), { selected: "model" });
  const decisions = rows(root, "data-decision");
  assert.equal(decisions.length, 2);
  assert.match(decisions[0].textContent, /sustituir/);
  assert.match(decisions[0].textContent, /sin justificación/);
  assert.match(decisions[1].textContent, /Bien\./);
});

test("clicking a result, a decision or a file opens it in the viewer", () => {
  const opened = [];
  const { root } = draw(modelStage(), { selected: "model", onOpen: (t) => opened.push(t) });
  const click = (row) => row.find((n) => n.tag === "button")[0].dispatch("click", {});
  click(rows(root, "data-result-id")[1]);
  click(rows(root, "data-decision")[1]);
  click(rows(root, "data-artifact-path")[3]);
  assert.deepEqual(opened, [
    model.resultTarget("model", "old"),
    model.resultTarget("model", "cur"),
    model.fileTarget("model", "m/suelto.png"),
  ]);
});

test("what the viewer shows is marked in the list", () => {
  const { root } = draw(modelStage(), { selected: "model", activeKey: model.keyOf(model.fileTarget("model", "m/ref.md")) });
  const marked = root.find((n) => n.tag === "button" && n.attributes["aria-current"] === "true");
  assert.equal(marked.length, 1);
  assert.match(marked[0].textContent, /Informe/);
});

test("a stage with nothing yet says so in each section", () => {
  const text = draw(data(), { selected: "model" }).root.textContent;
  assert.match(text, /todavía no tiene resultados/);
  assert.match(text, /Sin decisiones/);
  assert.match(text, /no tiene archivos/);
});

test("a cut listing of files says that more exist", () => {
  const text = draw(data({ artifacts: [artifact("m/a.md")], truncated: true }), { selected: "model" }).root.textContent;
  assert.match(text, /solo se muestran los primeros/i);
});

test("text from the journal is inserted as text, never as markup", () => {
  const hostile = data({
    results: [result("<img src=x onerror=alert(1)>", { envelope: { conclusion: "<b>x</b>" } })],
    artifacts: [artifact("<img src=y>.md", { label: "<script>alert(1)</script>" })],
    timeline: [{ seq: 1, kind: "result_recorded", stage: "model", result_id: "r", conclusion: "<img src=z>", recorded_at: "2025-03-01T10:00:00Z" }],
  });
  for (const selected of [null, "model"]) {
    const { root } = draw(hostile, { selected });
    assert.equal(root.find((n) => ["img", "script", "b"].includes(n.tag)).length, 0);
    assert.match(root.textContent, /<(img|b|script)/);
  }
});

test("a file row shows the skill that produced it, and an automatic registration is marked", () => {
  const { root } = draw(data({
    results: [result("cur")],
    artifacts: [
      artifact("m/informe.md", { label: "Informe", description: "Informe", skill: "ml-modeling-lab", auto: false }),
      artifact("m/curva.png", { description: null, skill: "ml-modeling-lab", auto: true, extension: ".png" }),
    ],
  }), { selected: "model" });
  const [declared, auto] = rows(root, "data-artifact-path");
  assert.match(declared.textContent, /Informe/);
  assert.match(declared.textContent, /ml-modeling-lab/);
  assert.doesNotMatch(declared.textContent, /registro automático/);
  assert.match(auto.textContent, /ml-modeling-lab/);
  assert.match(auto.textContent, /registro automático/);
});
