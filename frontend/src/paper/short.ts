import type { PaperPassage, PaperPayload } from "@/api/generated/api/paper";

const NEVER_SHORT: ReadonlySet<string | null> = new Set(["section_header", "title", "formula"]);

// Display only, and only for Docling's passages: a page view's rows are whole pages.
export function isShort(passage: PaperPassage, min: number): boolean {
  return passage.text.trim().length < min && !NEVER_SHORT.has(passage.label);
}

export function hideable(payload: PaperPayload, min: number | null): boolean {
  return payload.source === "docling" && min !== null && min > 0;
}

// The passages the feed renders, by index into the payload; `kept` stays shown however short it is.
export function shownIndexes(payload: PaperPayload, min: number | null, kept: Iterable<number>): number[] {
  const indexes = payload.passages.keys();
  if (!hideable(payload, min)) return [...indexes];
  const keep = new Set(kept);
  return [...indexes].filter((index) => keep.has(index) || !isShort(payload.passages[index]!, min!));
}

export function shortCount(payload: PaperPayload, min: number | null): number {
  return hideable(payload, min) ? payload.passages.filter((passage) => isShort(passage, min!)).length : 0;
}

// The row of the first shown passage at or after `index`, else the last row; -1 when nothing is shown.
export function rowOf(rows: readonly number[], index: number): number {
  let low = 0;
  let high = rows.length;
  while (low < high) {
    const middle = (low + high) >> 1;
    if (rows[middle]! < index) low = middle + 1;
    else high = middle;
  }
  return Math.min(low, rows.length - 1);
}
