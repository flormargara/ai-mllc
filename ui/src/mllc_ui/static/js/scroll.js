// Keeps the reader's place in a scrolling box across a redraw.
//
// The page itself does not scroll; the list and the viewer do. A redraw
// replaces what a box holds, and while late content (a file's text, for
// instance) is still on its way the box may be shorter than before, so the
// browser moves the reader up. `keepScroll` gives the position back right after
// the redraw and again once the late content has settled, unless the reader
// scrolled the box by hand in between.

const INPUT_EVENTS = ["wheel", "touchmove", "keydown", "pointerdown"];

const tracked = new WeakMap();

/** Remember whether the reader used the wheel, touch, keyboard or pointer on `box` since the last draw. */
function inputTracker(box) {
  let tracker = tracked.get(box);
  if (tracker) return tracker;
  tracker = { moved: false };
  if (typeof box.addEventListener === "function") {
    for (const type of INPUT_EVENTS) box.addEventListener(type, () => { tracker.moved = true; }, { passive: true });
  }
  tracked.set(box, tracker);
  return tracker;
}

/**
 * Run `draw` and leave `box` scrolled where it was. `pending` is a list of
 * promises started by the draw (read after `draw` returns); when they settle
 * the position is restored once more if the reader has not scrolled since.
 */
export function keepScroll(box, draw, pending = []) {
  if (!box) {
    draw();
    return;
  }
  const tracker = inputTracker(box);
  const top = box.scrollTop;
  const left = box.scrollLeft;
  tracker.moved = false;
  draw();
  const restore = () => {
    if (box.scrollTop !== top) box.scrollTop = top;
    if (box.scrollLeft !== left) box.scrollLeft = left;
  };
  restore();
  if (pending.length > 0) {
    Promise.allSettled(pending).then(() => {
      if (!tracker.moved) restore();
    });
  }
}
