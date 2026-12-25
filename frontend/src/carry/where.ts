import type { SectionEntry } from "@/api/generated/draft/dossier/sections";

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
// eslint-disable-next-line no-control-regex -- Python's splitlines also breaks on the file, group and record separators.
const BREAK = /\r\n|[\n\v\f\r\x1c-\x1e\x85\u2028\u2029]/;

// Python's `str.splitlines`, which the core numbers lines by.
export function splitLines(text: string): string[] {
  const found = text.split(BREAK);
  if (found.at(-1) === "") found.pop();
  return found;
}

// The core's sections (`draft dossier sections`), by the line of each heading: the page reads no heading itself.
export function headings(sections: readonly SectionEntry[]): Map<number, string> {
  return new Map(sections.map(({ start, title }) => [start, title]));
}

export function blocksOf({ first, last }: Lines): Picked {
  return { kind: "blocks", value: `${first}-${last}` };
}

// A title the draft repeats names no one section to the core, so that section goes by its lines.
export function sectionAt(sections: readonly SectionEntry[], line: number): Picked | null {
  const at = sections.findLastIndex(({ start }) => start <= line);
  if (at < 0) return null;
  const { start, level, title } = sections[at]!;
  if (sections.filter((heading) => heading.title === title).length < 2) return { kind: "section", value: title };
  const next = sections.slice(at + 1).find((heading) => heading.level <= level);
  return blocksOf({ first: start, last: next ? next.start - 1 : sections.at(-1)!.end });
}

function spans(text: string): Lines[] {
  const found: Lines[] = [];
  let fenced = false;
  splitLines(text).forEach((line, index) => {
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
  const lines = splitLines(text);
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
