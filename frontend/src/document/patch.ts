// Each top-level block is keyed by the HTML it was drawn from (its data-line makes the key unique), and a block whose
// key is unchanged is kept: a node under the pointer, or one a caller holds, outlives a redraw that leaves it alone.
export function patchChildren(root: HTMLElement, drawn: ReadonlyMap<string, Element>, html: string): Map<string, Element> {
  const template = document.createElement("template");
  template.innerHTML = html;
  const unused = new Map(drawn);
  const shown = new Map<string, Element>();
  const next = [...template.content.childNodes].map((node) => {
    if (!(node instanceof Element)) return node;
    const key = node.outerHTML;
    const element = unused.get(key) ?? node;
    unused.delete(key);
    shown.set(key, element);
    return element;
  });
  const wanted = new Set(next);
  [...root.childNodes].filter((node) => !wanted.has(node)).forEach((node) => node.remove());
  next.forEach((node, index) => {
    const at = root.childNodes[index];
    if (at !== node) root.insertBefore(node, at ?? null);
  });
  return shown;
}
