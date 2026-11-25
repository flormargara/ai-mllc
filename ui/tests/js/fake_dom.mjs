// A minimal DOM, just enough for the views' element builder to run under Node.

class FakeNode {}

class FakeText extends FakeNode {
  constructor(text) {
    super();
    this.text = text;
  }
  get textContent() {
    return this.text;
  }
}

class FakeElement extends FakeNode {
  constructor(tag) {
    super();
    this.tag = tag;
    this.attributes = {};
    this.children = [];
    this.listeners = {};
    this.style = {}; // what the page sets through the CSSOM
  }
  addEventListener(type, listener) {
    (this.listeners[type] ??= []).push(listener);
  }
  /** Fire the listeners registered for ``type`` (a stand-in for a user action). */
  dispatch(type, event = {}) {
    for (const listener of this.listeners[type] ?? []) listener({ target: this, ...event });
  }
  setAttribute(name, value) {
    this.attributes[name] = value;
  }
  append(...nodes) {
    for (const node of nodes) adopt(this, node);
    this.children.push(...nodes);
  }
  replaceChildren(...nodes) {
    for (const node of this.children) if (node instanceof FakeElement) node.parent = null;
    this.children = [];
    for (const node of nodes) adopt(this, node);
    this.children = [...nodes];
  }
  remove() {
    if (!this.parent) return;
    this.parent.children = this.parent.children.filter((c) => c !== this);
    this.parent = null;
  }
  get textContent() {
    return this.children.map((c) => c.textContent).join(" ");
  }
  find(predicate, found = []) {
    for (const child of this.children) {
      if (child instanceof FakeElement) {
        if (predicate(child)) found.push(child);
        child.find(predicate, found);
      }
    }
    return found;
  }
}

/** Move `node` under `parent`, as the DOM does when a node is inserted elsewhere. */
function adopt(parent, node) {
  if (!(node instanceof FakeElement)) return;
  node.remove();
  node.parent = parent;
}

export function installFakeDom() {
  globalThis.Node = FakeNode;
  globalThis.document = {
    createElement: (tag) => new FakeElement(tag),
    createTextNode: (text) => new FakeText(text),
  };
}

/** Wrap rendered nodes in a container so they can be queried. */
export function container(nodes) {
  const root = new FakeElement("div");
  root.append(...nodes.filter(Boolean)); // like the page's replaceContent
  return root;
}
