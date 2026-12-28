import type { LocationQuery } from "vue-router";

// With no key it is a place in the draft, not a citation.
export type Focus = { line: number | null; key: string | null };

function one(query: LocationQuery, name: string): string | null {
  const raw = query[name];
  return (Array.isArray(raw) ? raw[0] : raw) ?? null;
}

function lineIn(query: LocationQuery): number | null {
  const line = Number(one(query, "line"));
  return Number.isInteger(line) && line > 0 ? line : null;
}

export function focusOf(query: LocationQuery): { line: number | null; key: string } | null {
  const key = one(query, "key");
  return key ? { key, line: lineIn(query) } : null;
}

// The draft's own text also opens at a line alone, a check's finding.
export function placeOf(query: LocationQuery): Focus | null {
  const line = lineIn(query);
  return focusOf(query) ?? (line === null ? null : { line, key: null });
}

function escaped(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

// The exact key, never part of a longer one: a BibTeX key may hold ":", "." and "-", which end it only when no key
// character follows, as a sentence's full stop does.
export function names(text: string, key: string): boolean {
  return new RegExp(`(?<![\\w:.-])${escaped(key)}(?![\\w]|[:.-][\\w:.-])`).test(text);
}

function blocks(root: HTMLElement): HTMLElement[] {
  return [...root.querySelectorAll<HTMLElement>(":scope > [data-line]")];
}

export function citedLinesIn(root: HTMLElement, key: string): number[] {
  const chip = `.draft-cite[data-citekey="${CSS.escape(key)}"]`;
  return blocks(root)
    .filter((block) => block.querySelector(chip))
    .map((block) => Number(block.dataset.line));
}

function naming(root: HTMLElement, key: string): HTMLElement | undefined {
  const found = [...root.querySelectorAll<HTMLElement>("[data-line]")].filter((element) => names(element.textContent!, key));
  return found.find((element) => !found.some((other) => other !== element && element.contains(other)));
}

function atLine(root: HTMLElement, line: number): HTMLElement | undefined {
  const exact = root.querySelectorAll<HTMLElement>(`[data-line="${line}"]`);
  return exact.length ? exact[exact.length - 1] : blocks(root).filter((block) => Number(block.dataset.line) <= line).at(-1);
}

// The innermost element at the line (a heading, a paragraph, a table row), else the block before it; with no line,
// the first innermost element whose text names the key.
export function targetIn(root: HTMLElement, line: number | null, key: string): HTMLElement | null {
  root.querySelectorAll("[data-target]").forEach((element) => element.removeAttribute("data-target"));
  const found = (line === null ? naming(root, key) : atLine(root, line)) ?? null;
  found?.setAttribute("data-target", "");
  return found;
}

// The link's line starts the citing paragraph: TeX's cited lines hold the \cite, at or after it; Markdown's are the
// blocks' own lines, at or before it.
export function startAt(lines: number[], line: number | null, tex: boolean): number {
  if (line === null) return 0;
  if (!tex) return Math.max(0, lines.findLastIndex((candidate) => candidate <= line));
  const next = lines.findIndex((candidate) => candidate >= line);
  return next === -1 ? lines.length - 1 : next;
}

export function chooseIn(root: HTMLElement, line: number | null): void {
  root.querySelectorAll("[data-chosen]").forEach((element) => element.removeAttribute("data-chosen"));
  if (line !== null) [...root.querySelectorAll(`[data-line="${line}"]`)].at(-1)?.setAttribute("data-chosen", "");
}

function entries(root: HTMLElement): HTMLElement[] {
  return [...root.querySelectorAll<HTMLElement>("h1, h2, h3, h4, h5, h6, li, tbody tr, p")].filter((element) => !(element.tagName === "P" && element.parentElement!.tagName === "LI"));
}

// A display filter over the text the report holds: every entry not naming the key, itself or in the
// heading just above it, is hidden, and so is a heading with nothing left under it.
export function keepOnly(root: HTMLElement, key: string | undefined): number {
  let kept = 0;
  let under = false;
  // The headings that what comes next is under, outermost first.
  let open: HTMLElement[] = [];
  for (const entry of entries(root)) {
    const named = key === undefined || names(entry.textContent!, key);
    const heading = /^H\d$/.test(entry.tagName);
    if (heading) {
      open = [...open.filter((above) => above.tagName < entry.tagName), entry];
      under = named;
    } else if (named || under) kept += 1;
    entry.hidden = !named && (heading || !under);
    if (!entry.hidden) open.forEach((above) => (above.hidden = false));
  }
  return kept;
}
