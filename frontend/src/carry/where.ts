export interface Picked {
  kind: "section" | "blocks";
  // A heading's title as the core names it, or a line range "A-B" the core widens to whole blocks.
  value: string;
}

export interface Lines {
  first: number;
  last: number;
}

const FENCE = /^\s*(?:```|~~~)/;
const HEADING = /^(#{1,6})\s+(.*)$/;

// The core's own reading of a heading (`_sections.py`): code fences hold none, and a closing run of `#` is dropped.
export function headings(text: string): Map<number, string> {
  const found = new Map<number, string>();
  let fenced = false;
  text.split(/\r?\n/).forEach((line, index) => {
    if (FENCE.test(line)) fenced = !fenced;
    const heading = fenced ? null : HEADING.exec(line);
    if (heading) found.set(index + 1, heading[2]!.trim().replace(/#+$/, "").trimEnd());
  });
  return found;
}

export function sectionAt(text: string, line: number): Picked | null {
  const above = [...headings(text)].filter(([at]) => at <= line).at(-1);
  return above ? { kind: "section", value: above[1] } : null;
}

export function blocksOf({ first, last }: Lines): Picked {
  return { kind: "blocks", value: `${first}-${last}` };
}

function spans(text: string): Lines[] {
  const found: Lines[] = [];
  let fenced = false;
  text.split(/\r?\n/).forEach((line, index) => {
    if (!line.trim() && !fenced) return;
    if (FENCE.test(line)) fenced = !fenced;
    const open = found.at(-1);
    if (open?.last === index) open.last = index + 1;
    else found.push({ first: index + 1, last: index + 1 });
  });
  return found;
}

const FIGURE = /^<!--\s*figure:|!\[/m;

// What the selection bar names: the blank-line-separated blocks the lines touch, and how many hold a figure or image.
export function touched(text: string, { first, last }: Lines): { blocks: number; figures: number } {
  const lines = text.split(/\r?\n/);
  const found = spans(text).filter((span) => span.first <= last && span.last >= first);
  const figures = found.filter((span) => FIGURE.test(lines.slice(span.first - 1, span.last).join("\n")));
  return { blocks: found.length, figures: figures.length };
}

function topOf(root: Element, node: Node, offset: number, end: boolean): Element | null {
  let found: Node | null = node === root ? (root.childNodes[end ? offset - 1 : offset] ?? null) : node;
  while (found && found.parentNode !== root) found = found.parentNode;
  return found instanceof Element ? found : null;
}

function lineOf(element: Element): number | null {
  const line = (element as HTMLElement).dataset.line;
  return line === undefined ? null : Number(line);
}

// A block with no line of its own is snapped by its neighbours: the block before it starts the range, the one
// after it ends it.
function edge(root: Element, node: Node, offset: number, end: boolean, lines: number): number | null {
  const top = topOf(root, node, offset, end);
  if (!top) return null;
  const own = lineOf(top);
  if (own !== null) return own;
  for (let next = end ? top.nextElementSibling : top.previousElementSibling; next; next = end ? next.nextElementSibling : next.previousElementSibling) {
    const line = lineOf(next);
    if (line !== null) return end ? line - 1 : line;
  }
  return end ? lines : 1;
}

// The rendered blocks a selection touches, as source lines; read only, so the selection is left as it was.
export function readLines(root: Element, range: Range, lines: number): Lines | null {
  if (!root.contains(range.startContainer) || !root.contains(range.endContainer)) return null;
  const first = edge(root, range.startContainer, range.startOffset, false, lines);
  const last = edge(root, range.endContainer, range.endOffset, true, lines);
  return first === null || last === null ? null : { first, last: Math.max(first, last) };
}
