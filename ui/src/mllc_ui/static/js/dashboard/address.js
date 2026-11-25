// What the page address keeps of the dashboard, in its hash: the chosen stage
// (none means Historia), the visible viewers in layout order, the ones folded
// into tabs and which viewer has the focus. Plain functions over strings.
//
//   #etapa=<stage>&v=<key>&v=<key>&t=<key>&f=<index of the focused visible viewer>
//
// Viewers are named by their target key (see `model.js`); each value is
// percent-encoded, keeping `|` and `/` readable.

import { STAGE_LABELS } from "../helpers.js";
import { keyOf, targetOf } from "./model.js";

const encode = (value) => encodeURIComponent(value).replace(/%7C/g, "|").replace(/%2F/g, "/");

/**
 * The hash for `{ stage, viewers }`, where `viewers` is
 * `{ visible, folded, focus }` of target keys, or null. "" when it keeps nothing.
 */
export function writeAddress({ stage = null, viewers = null } = {}) {
  const parts = [];
  if (stage) parts.push(`etapa=${encode(stage)}`);
  if (viewers?.visible?.length) {
    for (const key of viewers.visible) parts.push(`v=${encode(key)}`);
    for (const key of viewers.folded ?? []) parts.push(`t=${encode(key)}`);
    const focus = viewers.visible.indexOf(viewers.focus);
    if (focus >= 0) parts.push(`f=${focus}`);
  }
  return parts.length ? `#${parts.join("&")}` : "";
}

function decode(value) {
  try {
    return decodeURIComponent(value);
  } catch {
    return null;
  }
}

/** The `[name, value]` pairs of a hash, decoded; a value that cannot be decoded is null. */
function pairs(hash) {
  const text = String(hash ?? "").replace(/^#/, "");
  if (!text) return [];
  return text.split("&").flatMap((part) => {
    const at = part.indexOf("=");
    return at < 0 ? [] : [[part.slice(0, at), decode(part.slice(at + 1))]];
  });
}

/**
 * What `hash` keeps: `{ stage, viewers }`. `stage` is null for Historia;
 * `viewers` is `{ visible, folded, focus }` of target keys, or null when the
 * hash names no visible viewer. `f` counts the `v` values as the link has
 * them, so dropping an invalid one does not move the focus to another viewer.
 */
export function readAddress(hash) {
  const found = pairs(hash);
  const all = (name) => found.filter(([n]) => n === name).map(([, value]) => value);
  const named = all("etapa")[0];
  const stage = Object.hasOwn(STAGE_LABELS, named ?? "") ? named : null;
  const inLink = all("v").map(keyFor);
  const visible = unique(inLink);
  if (!visible.length) return { stage, viewers: null };
  const folded = unique(all("t").map(keyFor)).filter((key) => !visible.includes(key));
  const focus = inLink[Number(all("f")[0])] ?? visible[0];
  return { stage, viewers: { visible, folded, focus } };
}

/** The key of the target `value` names, or null. */
const keyFor = (value) => keyOf(targetOf(value));

/** The keys, without nulls or repeats. */
const unique = (keys) => [...new Set(keys.filter(Boolean))];
