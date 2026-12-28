import type { PaperPassage, PaperPayload } from "@/api/generated/api/paper";

// Display only: the core's passage labels, and Docling's tables, as words. The page decides nothing from them.
const WORDS: Readonly<Record<string, string>> = {
  section_header: "Heading",
  list_item: "List item",
  table: "Table",
  formula: "Formula",
  title: "Title",
};

export const WHOLE = "A whole page is not quotable";

export function labelWord(label: string | null): string | null {
  return (label !== null && WORDS[label]) || null;
}

export function lineOf(passage: PaperPassage): string {
  const page = passage.page === null ? "Page unknown" : `Page ${passage.page}`;
  const word = labelWord(passage.label);
  return word ? `${page} · ${word}` : page;
}

export function nameOf(passage: PaperPassage, index: number, count: number, source: PaperPayload["source"]): string {
  if (source === "pages") return `Page ${passage.page} of ${count}`;
  const name = `Passage ${index + 1} of ${count}`;
  return passage.page === null ? name : `${name}, page ${passage.page}`;
}

export function plural(count: number, noun: string): string {
  return `${count} ${noun}${count === 1 ? "" : "s"}`;
}

export function countOf(payload: PaperPayload): string {
  const count = payload.passages.length;
  if (payload.source === "pages") return `pages · ${plural(count, "page")}`;
  if (payload.source === "docling") return `docling · ${plural(count, "passage")}`;
  return "no passages";
}
