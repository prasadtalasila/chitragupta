import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import type { UnitAcceptManyPayload } from "@/api/generated/draft/unit/accept-many";
import type { UnitContractPayload } from "@/api/generated/draft/unit/contract";
import type { ChapterRow, SpecPipelinePayload } from "@/api/generated/draft/spec/status";

export interface ChapterLine {
  id: string;
  number: string;
  title: string;
  state: ChapterRow["state"];
  units: string[];
  draft: string;
}

export interface PartGroup {
  id: string;
  title: string;
  chapters: ChapterLine[];
  accepted: number;
}

export type Filter = "all" | "needs" | "stale" | "accepted";

export const FILTERS: readonly { id: Filter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "needs", label: "Needs action" },
  { id: "stale", label: "Stale" },
  { id: "accepted", label: "Accepted" },
];

export const CHAPTER_VIEWS = ["GET /api/draft/unit/contract", "GET /api/draft/unit/status", "POST /api/draft/unit/accept", "POST /api/draft/unit/accept-many"] as const;

const UNNUMBERED = ["front", "back"];

function numberOf(part: string, counts: { chapter: number; appendix: number }): string {
  if (UNNUMBERED.includes(part)) return "";
  if (part === "appendices") return String.fromCharCode(64 + ++counts.appendix);
  return String(++counts.chapter);
}

// Parts in outline order, each with its chapters; the first unit's draft is the chapter's, as the outline is written today.
export function chapterGroups(pipeline: SpecPipelinePayload): PartGroup[] {
  const units = pipeline.units!;
  const counts = { chapter: 0, appendix: 0 };
  const groups: PartGroup[] = [];
  for (const chapter of units.chapters) {
    if (groups.at(-1)?.id !== chapter.part) groups.push({ id: chapter.part, title: chapter.part_title, chapters: [], accepted: 0 });
    const group = groups.at(-1)!;
    group.chapters.push({
      id: chapter.id,
      number: numberOf(chapter.part, counts),
      title: chapter.title,
      state: chapter.state,
      units: chapter.units,
      draft: units.units.find((row) => row.id === chapter.units[0])!.draft,
    });
    if (chapter.state === "accepted") group.accepted += 1;
  }
  return groups;
}

export function shown(line: ChapterLine, filter: Filter): boolean {
  return filter === "all" || (filter === "needs" ? line.state !== "accepted" : line.state === filter);
}

export function count(groups: readonly PartGroup[], filter: Filter): number {
  return groups.reduce((total, group) => total + group.chapters.filter((line) => shown(line, filter)).length, 0);
}

export const STATE_WORDS: Readonly<Record<ChapterRow["state"], string>> = {
  accepted: "accepted",
  stale: "changed since accepted",
  drafted: "drafted, not accepted",
  unwritten: "not written yet",
};

export type Primary = "Open" | "Re-accept" | "Accept" | "Write…";

export const PRIMARY: Readonly<Record<ChapterRow["state"], Primary>> = { accepted: "Open", stale: "Re-accept", drafted: "Accept", unwritten: "Write…" };

export function gateWord(line: ChapterLine, entry: StepsEntry | null): string {
  if (line.state === "unwritten") return "–";
  if (entry?.gate) return entry.gate.ok ? "OK" : "FAIL";
  return entry?.gate_problem ? "unknown" : "…";
}

export function agendaWord(line: ChapterLine, entry: StepsEntry | null): string {
  return line.state === "unwritten" || !entry?.agenda ? "–" : String(entry.agenda.items.length);
}

// A chapter the gate is known to refuse is not offered for a bulk accept; the core gates each one again.
export function ready(line: ChapterLine, entry: StepsEntry | null): boolean {
  return (line.state === "drafted" || line.state === "stale") && entry?.gate?.ok !== false;
}

export function nextLine(groups: readonly PartGroup[]): ChapterLine | null {
  return groups.flatMap((group) => group.chapters).find((line) => line.state !== "accepted") ?? null;
}

export function chapterWord(n: number): string {
  return `${n} chapter${n === 1 ? "" : "s"}`;
}

export function label(line: ChapterLine): string {
  return line.number ? `${line.number} ${line.title}` : line.title;
}

// The core's refusal names the book's path and the chapter's: the screen names them relative to the book.
export function relative(message: string, book: string): string {
  return message.replaceAll(`${book}/`, "").replaceAll(book, book.split("/").at(-1)!);
}

export function acceptedLines(payload: UnitAcceptManyPayload, lines: readonly ChapterLine[], book: string): string[] {
  const named = new Map(lines.flatMap((line) => line.units.map((unit) => [unit, label(line)] as const)));
  const done = payload.units.map((row) => {
    const name = named.get(row.unit) ?? row.unit;
    return row.accepted ? `✔ ${name} accepted at digest ${row.input_digest}.` : `✗ ${name} refused: ${relative(row.reason!, book)}`;
  });
  return [`Accepted ${payload.accepted} of ${payload.units.length}.`, ...done];
}

export function contractLines(payload: UnitContractPayload): string[] {
  return [
    payload.title,
    `In: ${payload.ancestor_titles.join(" > ")}`,
    `Draft: ${payload.draft.split("/").at(-1)}`,
    `Sources: ${payload.sources.join(", ") || "none"}`,
    `Input digest: ${payload.input_digest}`,
    `Outline: ${payload.signed_off ? "signed off" : "not signed off"}`,
    "",
    payload.brief,
  ];
}

export function writeRequest(payload: UnitContractPayload): string {
  return `Write “${payload.title}” (unit ${payload.unit}) in ${payload.draft}. Its brief from the outline:\n\n${payload.brief}`;
}
