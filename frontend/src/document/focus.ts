import type { LocationQuery } from "vue-router";

export type Focus = { line: number | null; key: string };

function one(query: LocationQuery, name: string): string | null {
  const raw = query[name];
  return (Array.isArray(raw) ? raw[0] : raw) ?? null;
}

export function focusOf(query: LocationQuery): Focus | null {
  const key = one(query, "key");
  if (!key) return null;
  const line = Number(one(query, "line"));
  return { key, line: Number.isInteger(line) && line > 0 ? line : null };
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

export function chooseIn(root: HTMLElement, line: number | null): void {
  root.querySelectorAll("[data-chosen]").forEach((element) => element.removeAttribute("data-chosen"));
  if (line !== null) [...root.querySelectorAll(`[data-line="${line}"]`)].at(-1)?.setAttribute("data-chosen", "");
}

function entries(root: HTMLElement): HTMLElement[] {
  return [...root.querySelectorAll<HTMLElement>("li, tbody tr, p")].filter((element) => !(element.tagName === "P" && element.parentElement!.tagName === "LI"));
}

// A display filter over the text the report holds: every entry not naming the key is hidden, headings stay.
export function keepOnly(root: HTMLElement, key: string | undefined): number {
  let kept = 0;
  for (const entry of entries(root)) {
    entry.hidden = key !== undefined && !names(entry.textContent!, key);
    if (!entry.hidden) kept += 1;
  }
  return kept;
}
