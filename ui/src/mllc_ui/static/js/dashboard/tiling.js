// Which viewers are open, which of them are visible, which are folded into
// tabs and which one has the focus. Plain functions over plain data: each one
// takes a state and returns a new one. Viewers are named by their target key
// (see `model.js`).
//
// A state is `{ capacity, visible, folded, focus, used, tick }`: `visible` in
// layout order (the first is the big one), `folded` with the most recently
// folded first, `used[key]` the tick of the key's last focus.

/** How many viewers fit side by side in a window `width` pixels wide. */
export function capacityFor(width) {
  if (width > 1600) return 3;
  if (width >= 1100) return 2;
  return 1;
}

/** No viewer open, room for `capacity`. */
export function empty(capacity) {
  return { capacity, visible: [], folded: [], focus: null, used: {}, tick: 0 };
}

function touch(state, key) {
  const tick = state.tick + 1;
  return { ...state, focus: key, tick, used: { ...state.used, [key]: tick } };
}

/**
 * Open `key`. A plain open replaces what the focused viewer shows; with
 * `side` it is added after the focused viewer instead.
 */
export function open(state, key, { side = false } = {}) {
  if (state.visible.includes(key)) return touch(state, key);
  const visible = [...state.visible];
  let folded = state.folded;
  const at = visible.indexOf(state.focus);
  if (folded.includes(key)) {
    folded = folded.filter((k) => k !== key);
    if (!side && at >= 0) {
      folded = [visible[at], ...folded];
      visible[at] = key;
    } else {
      visible.push(key);
    }
  } else if (!side && at >= 0) {
    visible[at] = key;
  } else {
    visible.splice(at >= 0 ? at + 1 : visible.length, 0, key);
  }
  return fit(touch({ ...state, visible, folded }, key));
}

/** Give `key` the focus, when it is visible. */
export function focus(state, key) {
  return state.visible.includes(key) && state.focus !== key ? touch(state, key) : state;
}

const lastUse = (state, key) => state.used[key] ?? 0;

/** Fold the viewers focused longest ago, never the focused one, until the visible ones fit. */
function fit(state) {
  let { visible, folded } = state;
  while (visible.length > Math.max(1, state.capacity)) {
    const victim = visible.filter((k) => k !== state.focus).sort((a, b) => lastUse(state, a) - lastUse(state, b))[0];
    visible = visible.filter((k) => k !== victim);
    folded = [victim, ...folded];
  }
  return { ...state, visible, folded };
}

/** Unfold tabs, the most recently folded first, while there is room. */
function fill(state) {
  const visible = [...state.visible];
  const folded = [...state.folded];
  while (visible.length < Math.max(1, state.capacity) && folded.length) visible.push(folded.shift());
  return { ...state, visible, folded };
}

/** Close `key`. Tabs take the free place; the focus moves to the visible viewer used last. */
export function close(state, key) {
  let next = fill({
    ...state,
    visible: state.visible.filter((k) => k !== key),
    folded: state.folded.filter((k) => k !== key),
  });
  const { [key]: _closed, ...used } = next.used;
  next = { ...next, used };
  if (state.focus !== key) return next;
  const latest = [...next.visible].sort((a, b) => lastUse(next, b) - lastUse(next, a))[0];
  return latest ? touch(next, latest) : { ...next, focus: null };
}

/** Leave `key` alone in sight and fold the other visible viewers, without closing them. */
export function solo(state, key) {
  if (!openKeys(state).includes(key)) return state;
  const others = state.visible.filter((k) => k !== key);
  return touch({ ...state, visible: [key], folded: [...others, ...state.folded.filter((k) => k !== key)] }, key);
}

/** The window changed size: room for `capacity` viewers. Folds or unfolds, never closes. */
export function withCapacity(state, capacity) {
  return fill(fit({ ...state, capacity }));
}

/**
 * The state for a kept layout `{ visible, folded, focus }` (see `address.js`)
 * in room for `capacity`. Tabs stay tabs, as after "solo". When the visible
 * viewers do not fit, the focused one and the first ones stay; the others
 * fold, ahead of the kept tabs.
 */
export function restore(capacity, { visible = [], folded = [], focus = null }) {
  const used = Object.fromEntries(visible.map((key, at) => [key, visible.length - at]));
  const state = { ...empty(capacity), visible: [...visible], folded: [...folded], used, tick: visible.length };
  const focused = visible.includes(focus) ? focus : visible[0];
  return focused ? fit(touch(state, focused)) : fill(state);
}
export function openKeys(state) {
  return [...state.visible, ...state.folded];
}
