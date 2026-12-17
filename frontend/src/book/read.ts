import type { SpecPipelinePayload } from "@/api/generated/draft/spec/status";

import type { Assembly, Built } from "./assemble";

export type Format = "pdf" | "tex" | "md" | "docx";
export type BuiltChapter = Assembly["chapters"][number];

export const BOOK_CHOICE = "book";

export const FORMAT_LABELS: Readonly<Record<Format, string>> = { pdf: "PDF", tex: "LaTeX", md: "Markdown", docx: "Word" };

const MATTER_LABELS: Readonly<Record<BuiltChapter["matter"], string>> = { front: "Front matter", main: "", appendices: "Appendices", back: "Back matter" };

export interface Choice {
  id: string;
  label: string;
  range: string;
}

export interface Group {
  label: string;
  choices: Choice[];
}

export interface Offer {
  format: Format;
  path: string | null;
  note: string;
  reason: string | null;
}

export function rangeOf(chapter: BuiltChapter): string {
  const { first_page: first, last_page: last } = chapter;
  if (first === null || last === null) return "no PDF of its own";
  return first === last ? `page ${first}` : `pages ${first}–${last}`;
}

function bookFile(assembly: Assembly, kind: Built["kind"]): string | null {
  return assembly.files.find((file) => file.kind === kind)?.path ?? null;
}

function partTitles(pipeline: SpecPipelinePayload): Map<string, string> {
  return new Map((pipeline.units?.chapters ?? []).map((row) => [row.part, row.part_title]));
}

// The Show menu: the entire book when it was built, then the chapters under the part they sit in, in the outline's order.
export function groups(assembly: Assembly, pipeline: SpecPipelinePayload): Group[] {
  const titles = partTitles(pipeline);
  const found: Group[] = [];
  const built = bookFile(assembly, "book_pdf") ?? bookFile(assembly, "book_tex");
  if (built !== null) {
    const pages = assembly.pdf?.pages;
    found.push({ label: "", choices: [{ id: BOOK_CHOICE, label: "Entire book", range: pages ? `${pages} pages` : built }] });
  }
  for (const chapter of assembly.chapters) {
    const label = MATTER_LABELS[chapter.matter] || (titles.get(chapter.part) ?? chapter.part);
    const group = found.find((each) => each.label === label) ?? found[found.push({ label, choices: [] }) - 1]!;
    group.choices.push({ id: chapter.id, label: chapter.title, range: rangeOf(chapter) });
  }
  return found;
}

function chapterOf(assembly: Assembly, id: string): BuiltChapter {
  return assembly.chapters.find((chapter) => chapter.id === id)!;
}

export function firstChoice(found: Group[], wanted: string | null): string | null {
  const all = found.flatMap((group) => group.choices);
  return all.find((choice) => choice.id === wanted)?.id ?? all[0]?.id ?? null;
}

const FAILED = "its standalone render did not finish; the assembly's Chapter Markdown and Word step says why";

// The tabs for one choice. The entire book offers the formats that exist; a chapter offers all four, a missing one with its reason.
export function offers(assembly: Assembly, choice: string): Offer[] {
  if (choice === BOOK_CHOICE) {
    return (["pdf", "tex"] as const)
      .map((format): Offer => {
        const path = bookFile(assembly, format === "pdf" ? "book_pdf" : "book_tex");
        return { format, path, note: format === "pdf" ? "The whole book as built." : "book.tex, the whole book as LaTeX. View only.", reason: null };
      })
      .filter((offer) => offer.path !== null);
  }
  const chapter = chapterOf(assembly, choice);
  return [
    { format: "pdf", path: chapter.pdf, note: "The chapter's pages, cut from book.pdf, so numbering and citations read as they do in the book.", reason: "its page range is unknown, so book.pdf was not cut for it" },
    { format: "tex", path: chapter.tex, note: "The chapter as the book includes it, with citations resolved in the book's one bibliography.", reason: "its fragment was not written" },
    { format: "md", path: chapter.md, note: "The chapter's standalone render, with its own reference list, not the book's.", reason: FAILED },
    { format: "docx", path: chapter.docx, note: "The chapter's standalone render, with its own reference list, not the book's. Download only.", reason: FAILED },
  ];
}

export type Freshness = { kind: "never" } | { kind: "unfinished"; state: Assembly["state"] } | { kind: "stale"; lines: string[] } | { kind: "current" };

// Stale: the Assemble stop sees a newer unit or record, or can no longer build, or the outline has a chapter the book lacks. The inputs digests stay the assembly's own.
export function freshness(assembly: Assembly | null, pipeline: SpecPipelinePayload): Freshness {
  if (assembly === null) return { kind: "never" };
  if (assembly.state !== "done") return { kind: "unfinished", state: assembly.state };
  const lines: string[] = [];
  const stop = pipeline.stops.find((found) => found.id === "assemble")!;
  if (stop.state === "stale") lines.push("A chapter or its acceptance changed after the book was built.");
  if (stop.state === "blocked") lines.push("The outline or a chapter has changed since it was signed or accepted, so the book no longer matches them.");
  const built = new Set(assembly.chapters.map((chapter) => chapter.id));
  const missing = (pipeline.units?.units ?? []).filter((row) => !built.has(row.id));
  if (missing.length) lines.push(`Not in the built book: ${missing.map((row) => row.title).join(", ")}.`);
  return lines.length ? { kind: "stale", lines } : { kind: "current" };
}
