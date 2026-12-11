function keyOf(node: Node): string {
  return node instanceof Element ? node.outerHTML : `${node.nodeName}:${node.textContent}`;
}

// Only the run of blocks whose HTML changed is replaced: a node under the pointer, or one a caller holds, outlives
// a redraw that leaves it alone, as the ledger's titles arriving after the first paint is.
export function patchChildren(root: HTMLElement, drawn: readonly string[], html: string): string[] {
  const template = document.createElement("template");
  template.innerHTML = html;
  const next = [...template.content.childNodes];
  const keys = next.map(keyOf);
  const old = [...root.childNodes];
  let start = 0;
  while (start < keys.length && start < drawn.length && keys[start] === drawn[start]) start += 1;
  let end = 0;
  while (end < keys.length - start && end < drawn.length - start && keys[keys.length - 1 - end] === drawn[drawn.length - 1 - end]) end += 1;
  const after = old[old.length - end] ?? null;
  old.slice(start, old.length - end).forEach((node) => node.remove());
  next.slice(start, next.length - end).forEach((node) => root.insertBefore(node, after));
  return keys;
}
