// Small pieces the panel shares: the Spanish label of each selection and the
// test for a non-blank text.

export const SELECTION_LABELS = {
  vigente: "Vigente",
  aceptado: "Aceptado",
  en_exploracion: "En exploración",
  sustituido: "Sustituido",
  descartado: "Descartado",
};

/** Whether ``value`` is a string with something other than whitespace in it. */
export const isText = (value) => typeof value === "string" && value.trim() !== "";
