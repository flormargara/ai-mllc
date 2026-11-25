// What the viewer shows for a result: the whole envelope (only the fields that
// are present), its selection and validity, the decisions on it, its golden
// rule evaluations, what it depends on and the files it references.
//
// Everything is inserted as text nodes: the journal is written by an agent.

import { formatDateTime, h, shortId, stageLabel } from "../helpers.js";
import { SELECTION_LABELS, isText } from "../view_parts.js";
import { fileTarget, filesOf, resultTarget } from "./model.js";
import { besideButton, blockingRules, fileMarks, fileTitle, openButton, resultCode, resultPills, skillOf } from "./parts.js";

const ENVELOPE_FIELDS = [
  ["conclusion", "Conclusión"],
  ["interpretation", "Interpretación"],
  ["recommendation", "Recomendación"],
  ["evidence", "Evidencia"],
  ["assumptions", "Supuestos"],
  ["limitations", "Límites"],
  ["unknowns", "Incógnitas"],
];

const VALIDITY_LABELS = { valido: "Válido", requiere_revision: "Requiere revisión" };

const OUTCOME_LABELS = {
  cumple: "Cumple",
  no_cumple: "No cumple",
  no_aplica: "No aplica",
  evidencia_insuficiente: "Evidencia insuficiente",
};

const FORCE_LABELS = { bloqueante: "Bloqueante", alerta: "Alerta", sugerencia: "Sugerencia" };

/** The non-blank text items of a prose field or a list field, or []. */
function textItems(value) {
  if (Array.isArray(value)) return value.filter(isText);
  return isText(value) ? [value] : [];
}

function label(labels, key) {
  return labels[key] ?? (isText(key) ? key : "sin dato");
}

/** The title a result is known by: its conclusion, else its id. */
export function resultTitle(result) {
  const [conclusion] = textItems(result.envelope?.conclusion);
  return conclusion ?? `Resultado ${shortId(result.result_id)}`;
}

function reviewNote(result) {
  const rules = blockingRules(result);
  const review = result.validity === "requiere_revision";
  if (rules.length > 0) {
    const names = rules.map((r) => r.rule_id).filter(isText).join(", ");
    const text = review
      ? `Una regla bloqueante no se cumplió${names ? ` (${names})` : ""}: el resultado requiere revisión.`
      : `Una regla bloqueante no se cumplió${names ? ` (${names})` : ""}, pero la revisión ya se resolvió con una revalidación.`;
    return h("p", { class: "callout tone-needs_review", role: "note" }, text);
  }
  if (review) {
    return h("p", { class: "callout tone-needs_review", role: "note" },
      "Un resultado del que depende fue sustituido o descartado: conviene revisar si todavía se sostiene.");
  }
  return null;
}

function standing(result) {
  return h("dl", { class: "facts" },
    h("div", {}, h("dt", {}, "Selección"), h("dd", {}, label(SELECTION_LABELS, result.selection))),
    h("div", {}, h("dt", {}, "Validez"), h("dd", {}, label(VALIDITY_LABELS, result.validity))),
    isText(result.recorded_at)
      ? h("div", {}, h("dt", {}, "Registrado"), h("dd", {}, formatDateTime(result.recorded_at)))
      : null);
}

function envelopeSection(envelope) {
  const rows = [];
  for (const [key, title] of ENVELOPE_FIELDS) {
    const items = textItems(envelope?.[key]);
    if (items.length === 0) continue;
    const value = Array.isArray(envelope[key])
      ? h("ul", {}, items.map((item) => h("li", {}, item)))
      : h("p", {}, items[0]);
    rows.push(h("div", { class: "field" }, h("dt", {}, title), h("dd", {}, value)));
  }
  if (rows.length === 0) return h("p", { class: "muted" }, "El resultado no registró campos de contenido.");
  return h("dl", { class: "fields" }, rows);
}

function section(title, ...content) {
  return h("section", { class: "viewer-section" }, h("h3", {}, title), ...content);
}

function decisionItem(decision) {
  const who = isText(decision.decided_by) ? decision.decided_by : "autor no registrado";
  const when = isText(decision.recorded_at) ? formatDateTime(decision.recorded_at) : "fecha no registrada";
  return h("li", { class: "decision" },
    h("p", {}, h("strong", {}, label({}, decision.decision)), ` · ${who} · ${when}`),
    isText(decision.rationale)
      ? h("p", { class: "rationale" }, decision.rationale)
      : h("p", { class: "rationale muted" }, "sin justificación"));
}

function evaluationItem(evaluation) {
  const version = Number.isFinite(evaluation.rule_version) ? ` v${evaluation.rule_version}` : "";
  const evidence = textItems(evaluation.evidence);
  return h("li", { class: `evaluation${evaluation.blocking ? " evaluation-blocking" : ""}` },
    h("p", {},
      h("code", {}, isText(evaluation.rule_id) ? evaluation.rule_id : "regla sin nombre"),
      version,
      " · ", h("strong", {}, label(OUTCOME_LABELS, evaluation.outcome)),
      " · ", label(FORCE_LABELS, evaluation.effective_force)),
    evidence.length ? h("ul", { class: "evidence" }, evidence.map((item) => h("li", {}, item))) : null);
}

function dependencyItem(dependency, onOpen) {
  const stage = dependency.stage ? stageLabel(dependency.stage) : "Etapa desconocida";
  if (!dependency.stage) return h("li", {}, h("span", {}, `${stage} · `, resultCode(dependency.result_id)));
  const target = resultTarget(dependency.stage, dependency.result_id);
  return h("li", {},
    openButton(target, onOpen, { class: "link" }, `${stage} · `, resultCode(dependency.result_id)),
    besideButton(target, onOpen, `${stage} · ${dependency.result_id}`));
}

function fileItem(stage, artifact, onOpen) {
  const target = fileTarget(stage, artifact.path);
  return h("li", { class: "file-chip-item" },
    openButton(target, onOpen,
      { class: "file-chip", title: `${artifact.path} · Ctrl/Cmd+clic: abrir al lado`, "data-artifact-path": artifact.path },
      fileTitle(artifact), skillOf(artifact) ? h("span", { class: "file-skill" }, skillOf(artifact)) : null, fileMarks(artifact)),
    besideButton(target, onOpen, fileTitle(artifact)));
}

function body(stage, result, files, onOpen) {
  const decisions = result.decisions ?? [];
  const evaluations = result.rule_evaluations ?? [];
  const dependencies = result.depends_on ?? [];
  return [
    reviewNote(result),
    standing(result),
    envelopeSection(result.envelope),
    section("Decisiones", decisions.length
      ? h("ul", { class: "decisions" }, decisions.map(decisionItem))
      : h("p", { class: "muted" }, "Sin decisiones registradas.")),
    section("Golden rules", evaluations.length
      ? h("ul", { class: "evaluations" }, evaluations.map(evaluationItem))
      : h("p", { class: "muted" }, "Sin evaluaciones de golden rules.")),
    section("Depende de", dependencies.length
      ? h("ul", { class: "dependencies" }, dependencies.map((d) => dependencyItem(d, onOpen)))
      : h("p", { class: "muted" }, "No depende de otros resultados.")),
    section("Archivos", files.length
      ? h("ul", { class: "file-chips" }, files.map((a) => fileItem(stage, a, onOpen)))
      : h("p", { class: "muted" }, "No referencia archivos.")),
  ];
}

/**
 * The viewer content for a resolved result target (see `model.resolveTarget`):
 * `{ kind, title, sub, aside, signature, body() }`. `onOpen(target)` is called
 * when a link inside it is followed. The body is rebuilt only when the
 * signature changes.
 */
export function resultView({ target, stageData, result }, { onOpen = () => {} } = {}) {
  const stage = target.stage;
  if (!result) {
    return {
      kind: "Resultado",
      title: stageLabel(stage),
      sub: resultCode(target.ref),
      aside: null,
      signature: "gone",
      body: () => h("p", { class: "muted" }, "Este resultado ya no aparece en la etapa."),
    };
  }
  const files = filesOf(stageData, result.result_id);
  return {
    kind: "Resultado",
    title: resultTitle(result),
    sub: [
      h("span", {}, stageLabel(stage)),
      resultCode(result.result_id),
      isText(result.recorded_at) ? h("span", {}, formatDateTime(result.recorded_at)) : null,
    ].filter(Boolean),
    aside: resultPills(result),
    signature: JSON.stringify([result, files.map((a) => [a.path, a.label, a.skill, a.auto, a.state])]),
    body: () => body(stage, result, files, onOpen),
  };
}
