import assert from "node:assert/strict";
import { before, test } from "node:test";

import { container, installFakeDom } from "./fake_dom.mjs";

let view, model, h;

before(async () => {
  installFakeDom();
  view = await import("../../src/mllc_ui/static/js/dashboard/result_view.js");
  model = await import("../../src/mllc_ui/static/js/dashboard/model.js");
  ({ h } = await import("../../src/mllc_ui/static/js/helpers.js"));
});

function result(overrides = {}) {
  return {
    result_id: "result_aaaaaaaaaaaa",
    recorded_at: "2025-03-01T10:00:00Z",
    selection: "vigente",
    validity: "valido",
    depends_on: [],
    envelope: { conclusion: "Una conclusión." },
    decisions: [],
    rule_evaluations: [],
    ...overrides,
  };
}

/** The viewer content for `shown`, with `artifacts` as the stage's files. */
function content(shown, { artifacts = [], onOpen = () => {} } = {}) {
  const stageData = { summary: { stage: "dataset" }, results: [shown], artifacts };
  return view.resultView({ target: model.resultTarget("dataset", shown.result_id), stageData, result: shown }, { onOpen });
}

const body = (shown, options) => container([content(shown, options).body()].flat());
const head = (shown) => {
  const c = content(shown);
  return container([h("span", {}, c.title), c.sub, c.aside].flat());
};

test("the header names the result by its conclusion, with its stage, id and selection", () => {
  const text = head(result()).textContent;
  assert.match(text, /Una conclusión\./);
  assert.match(text, /Dataset/);
  assert.match(text, /result_aaaaa…/);
  assert.match(text, /Vigente/);
});

test("a result without a conclusion is named by its id", () => {
  assert.match(head(result({ envelope: {} })).textContent, /Resultado result_aaaaa…/);
});

test("only the envelope fields that are present are shown, with their labels", () => {
  const sparse = result({ envelope: { conclusion: "Solo esto.", evidence: "", assumptions: [], limitations: ["Un límite."] } });
  const text = body(sparse).textContent;
  assert.match(text, /Conclusión\s+Solo esto\./);
  assert.match(text, /Límites/);
  assert.match(text, /Un límite\./);
  for (const absent of ["Evidencia", "Supuestos", "Interpretación", "Recomendación", "Incógnitas"]) {
    assert.doesNotMatch(text, new RegExp(absent));
  }
  assert.doesNotMatch(text, /undefined|null|\[object/);
});

test("a result whose envelope is almost empty is shown without empty fields or errors", () => {
  for (const envelope of [{}, { conclusion: "" }, { evidence: [] }, { conclusion: null }, null]) {
    const root = body(result({ envelope }));
    assert.equal(root.find((n) => n.tag === "dt" && /Conclusión|Evidencia/.test(n.textContent)).length, 0);
    assert.doesNotMatch(root.textContent, /undefined|null|\[object/);
    assert.doesNotMatch(head(result({ envelope })).textContent, /undefined|null/);
  }
});

test("list fields show every item and evidence may be prose or a list", () => {
  const rich = result({ envelope: { evidence: ["uno", "dos"], assumptions: ["a1", "a2"], recommendation: "Hacer X." } });
  const root = body(rich);
  assert.equal(root.find((n) => n.tag === "li" && /^(uno|dos|a1|a2)$/.test(n.textContent)).length, 4);
  assert.match(root.textContent, /Recomendación\s+Hacer X\./);
});

test("selection and validity are both stated", () => {
  const text = body(result()).textContent;
  assert.match(text, /Vigente/);
  assert.match(text, /Válido/);
});

test("a decision shows its kind, who, when and why", () => {
  const decided = result({ decisions: [{ decision: "aceptar", decided_by: "data_scientist", rationale: "Porque sí.", recorded_at: "2025-03-01T11:00:00Z" }] });
  const text = body(decided).textContent;
  assert.match(text, /aceptar/);
  assert.match(text, /data_scientist/);
  assert.match(text, /Porque sí\./);
  assert.match(text, /2025/);
});

test("a decision without a reason says 'sin justificación'", () => {
  for (const rationale of [null, undefined, "", "   "]) {
    const decided = result({ decisions: [{ decision: "aceptar", decided_by: "ds", rationale, recorded_at: "2025-03-01T11:00:00Z" }] });
    const root = body(decided);
    assert.match(root.textContent, /sin justificación/);
    assert.doesNotMatch(root.textContent, /undefined|null/);
  }
});

test("a result with no decisions says so", () => {
  assert.match(body(result()).textContent, /Sin decisiones/);
});

test("a decision with missing fields still renders", () => {
  const root = body(result({ decisions: [{ decision: "descartar" }] }));
  assert.match(root.textContent, /descartar/);
  assert.doesNotMatch(root.textContent, /undefined|null|Invalid/);
});

test("a golden rule evaluation shows the rule, its version, the outcome, the force and the evidence", () => {
  const evaluated = result({
    rule_evaluations: [{ rule_id: "features-as-of-sin-leakage", rule_version: 2, outcome: "no_cumple", effective_force: "bloqueante", blocking: true, evidence: "Usa el futuro." }],
  });
  const text = body(evaluated).textContent;
  assert.match(text, /features-as-of-sin-leakage/);
  assert.match(text, /v2/);
  assert.match(text, /No cumple/);
  assert.match(text, /Bloqueante/);
  assert.match(text, /Usa el futuro\./);
});

test("a result with no golden rule evaluations says so", () => {
  assert.match(body(result()).textContent, /Sin evaluaciones/);
});

test("a result needing review and one with a blocking rule are told apart", () => {
  const review = content(result({ validity: "requiere_revision" }));
  const blocked = content(result({
    rule_evaluations: [{ rule_id: "r", rule_version: 1, outcome: "no_cumple", effective_force: "bloqueante", blocking: true }],
  }));
  const plain = content(result());
  const asideText = (c) => container([c.aside].flat()).textContent;
  assert.match(asideText(review), /Requiere revisión/);
  assert.doesNotMatch(asideText(review), /Regla bloqueante/);
  assert.match(asideText(blocked), /Regla bloqueante/);
  assert.doesNotMatch(asideText(blocked), /Requiere revisión/);
  assert.doesNotMatch(asideText(plain), /Requiere revisión|Regla bloqueante/);
});

test("a result both marked for review and blocked by a rule shows both", () => {
  const both = content(result({
    validity: "requiere_revision",
    rule_evaluations: [{ rule_id: "r", rule_version: 1, outcome: "no_cumple", effective_force: "bloqueante", blocking: true }],
  }));
  const text = container([both.aside].flat()).textContent;
  assert.match(text, /Requiere revisión/);
  assert.match(text, /Regla bloqueante/);
});

test("a non-blocking evaluation does not raise the blocked mark", () => {
  const alert = content(result({ rule_evaluations: [{ rule_id: "r", rule_version: 1, outcome: "no_cumple", effective_force: "alerta", blocking: false }] }));
  assert.doesNotMatch(container([alert.aside].flat()).textContent, /Regla bloqueante/);
});

test("the review note explains the cause", () => {
  assert.match(body(result({ validity: "requiere_revision" })).textContent, /sustituido|descartado/);
  const ruled = result({
    validity: "requiere_revision",
    rule_evaluations: [{ rule_id: "regla-x", rule_version: 1, outcome: "no_cumple", effective_force: "bloqueante", blocking: true }],
  });
  assert.match(body(ruled).textContent, /regla-x/);
});

test("dependencies name the stage and the result they come from, and open it", () => {
  const opened = [];
  const dependent = result({ depends_on: [{ result_id: "result_upstream0001", stage: "features" }] });
  const root = body(dependent, { onOpen: (target, how) => opened.push([target, how]) });
  assert.match(root.textContent, /Depende de/);
  assert.match(root.textContent, /Features/);
  assert.match(root.textContent, /result_upstr/);
  const link = root.find((n) => n.tag === "button" && /result_upstr/.test(n.textContent))[0];
  link.dispatch("click", {});
  assert.deepEqual(opened[0][0], model.resultTarget("features", "result_upstream0001"));
});

test("a result with no dependencies says it starts from nothing", () => {
  assert.match(body(result()).textContent, /No depende de otros resultados/);
});

test("the files the result references are listed and open in the viewer", () => {
  const opened = [];
  const artifacts = [
    { path: "mllc-artifacts/dataset/a.md", name: "a.md", label: "Informe A", origin: "referenced", result_id: "result_aaaaaaaaaaaa", state: "found" },
    { path: "mllc-artifacts/dataset/b.md", name: "b.md", label: null, origin: "unreferenced", result_id: null, state: "found" },
    { path: "mllc-artifacts/dataset/c.md", name: "c.md", label: null, origin: "referenced", result_id: "other", state: "found" },
  ];
  const root = body(result(), { artifacts, onOpen: (target) => opened.push(target) });
  const buttons = root.find((n) => n.tag === "button" && "data-artifact-path" in n.attributes);
  assert.deepEqual(buttons.map((b) => b.attributes["data-artifact-path"]), ["mllc-artifacts/dataset/a.md"]);
  assert.match(buttons[0].textContent, /Informe A/);
  buttons[0].dispatch("click", {});
  assert.deepEqual(opened, [model.fileTarget("dataset", "mllc-artifacts/dataset/a.md")]);
});

test("a result with no files says so", () => {
  assert.match(body(result()).textContent, /No referencia archivos/);
});

test("a result that is gone says it no longer appears in the stage", () => {
  const gone = view.resultView({ target: model.resultTarget("model", "result_gone"), stageData: { results: [], artifacts: [] }, result: null }, {});
  assert.match(container([gone.body()].flat()).textContent, /ya no aparece en la etapa/);
});

test("the signature changes when the result changes and only then", () => {
  const a = content(result()).signature;
  assert.equal(content(result()).signature, a);
  assert.notEqual(content(result({ decisions: [{ decision: "aceptar" }] })).signature, a);
});

test("text from the journal is never interpreted as markup", () => {
  const hostile = result({
    result_id: "<img src=x onerror=alert(1)>",
    envelope: { conclusion: "<img src=x onerror=alert(1)>", assumptions: ["<script>alert(1)</script>"] },
    decisions: [{ decision: "aceptar", decided_by: "<b>x</b>", rationale: "<img src=y>", recorded_at: "2025-03-01T11:00:00Z" }],
  });
  const c = content(hostile);
  const root = container([h("span", {}, c.title), c.sub, c.aside, c.body()].flat());
  assert.equal(root.find((n) => ["img", "script", "b"].includes(n.tag)).length, 0);
  assert.match(root.textContent, /<img src=x onerror=alert\(1\)>/);
});

test("the files of a result show their skill, and an automatic registration is marked", () => {
  const artifacts = [
    { path: "mllc-artifacts/dataset/a.md", name: "a.md", label: "Informe A", description: "Informe A", skill: "modeling-dataset-builder", auto: false, origin: "referenced", result_id: "result_aaaaaaaaaaaa", state: "found" },
    { path: "mllc-artifacts/dataset/b.csv", name: "b.csv", label: null, description: null, skill: "modeling-dataset-builder", auto: true, origin: "referenced", result_id: "result_aaaaaaaaaaaa", state: "found" },
  ];
  const root = body(result(), { artifacts });
  const items = root.find((n) => n.tag === "li" && String(n.attributes.class ?? "").includes("file-chip-item"));
  assert.equal(items.length, 2);
  assert.match(items[0].textContent, /Informe A/);
  assert.match(items[0].textContent, /modeling-dataset-builder/);
  assert.doesNotMatch(items[0].textContent, /registro automático/);
  assert.match(items[1].textContent, /b\.csv/);
  assert.match(items[1].textContent, /registro automático/);
});
