import type { BookStatusPayload } from "@/api/generated/draft/book/status";
import type { SpecPipelinePayload } from "@/api/generated/draft/spec/status";

import type { Stage } from "./stageUrl";

export type Assembly = NonNullable<BookStatusPayload["assembly"]>;
export type Step = Assembly["steps"][number];
export type Built = Assembly["files"][number];

export interface Mark {
  icon: string;
  words: string;
}

export const STEP_MARKS: Readonly<Record<Step["state"], Mark>> = {
  pending: { icon: "○", words: "waiting" },
  running: { icon: "◉", words: "running" },
  ok: { icon: "✔", words: "done" },
  warn: { icon: "⚠", words: "done, with findings" },
  failed: { icon: "✗", words: "failed" },
  skipped: { icon: "–", words: "not run" },
};

export const RULE_WORDS: Readonly<Record<Step["rule"], string>> = { stops: "stops on failure", reports: "reports only" };

export interface Check {
  id: "outline" | "chapters" | "author";
  ok: boolean;
  label: string;
  note: string;
  stage: Stage;
}

const SHOWN = 3;

function notAccepted(pipeline: SpecPipelinePayload): string {
  const rows = pipeline.units!.chapters.filter((row) => row.state !== "accepted");
  const named = rows.slice(0, SHOWN).map((row) => `${row.title} is ${row.state}`);
  return `${pipeline.units!.chapters.length - rows.length} of ${pipeline.units!.chapters.length}: ${named.join(", ")}${rows.length > SHOWN ? ", and more" : ""}`;
}

// What must hold before a run, each with the stage that fixes it; the assembly's own first step checks them again.
export function checks(pipeline: SpecPipelinePayload, author: string | null): Check[] {
  const signed = pipeline.spec?.state === "signed";
  const units = pipeline.units;
  const all = units !== null && units.chapters.length > 0 && units.chapters.every((row) => row.state === "accepted");
  return [
    { id: "outline", ok: signed, label: "Outline signed", note: signed ? `digest ${pipeline.spec!.recorded}` : (pipeline.stops.find((stop) => stop.id === "signoff_1")?.detail ?? "The outline does not parse."), stage: "outline" },
    { id: "chapters", ok: all, label: "Every chapter accepted", note: units === null ? "The outline does not parse." : units.chapters.length === 0 ? "The outline has no chapters." : all ? `${units.chapters.length} of ${units.chapters.length}` : notAccepted(pipeline), stage: "chapters" },
    { id: "author", ok: author !== null && author !== "", label: "Author named", note: author ? `the outline has an "- author:" line` : `the outline has no "- author:" line; name one in the dialog, for that build only`, stage: "outline" },
  ];
}

// The dialog names an author for one build, so the outline's own line is not what holds the run back.
export function ready(found: Check[]): boolean {
  return found.every((check) => check.ok || check.id === "author");
}

export type View = "running" | "done" | "stopped" | "idle";

export function viewOf(assembly: Assembly | null, live: boolean): View {
  if (live) return "running";
  if (assembly === null) return "idle";
  return assembly.state === "done" ? "done" : "stopped";
}

// A run that started before this job did is the previous run's file: not yet this run's.
export function currentRun(assembly: Assembly | null, startedAt: string): Assembly | null {
  return assembly !== null && assembly.started >= startedAt ? assembly : null;
}

export function progress(assembly: Assembly): string {
  const total = assembly.steps.length;
  const at = assembly.steps.find((step) => step.state === "running");
  const number = at ? at.number : assembly.steps.filter((step) => step.state !== "pending").length + 1;
  return `Step ${Math.min(number, total)} of ${total}`;
}

export function elapsed(from: string, to: string | null, now: Date): string {
  const seconds = Math.max(0, Math.round(((to === null ? now.getTime() : new Date(to).getTime()) - new Date(from).getTime()) / 1000));
  if (seconds < 60) return `${seconds} s`;
  const minutes = Math.floor(seconds / 60);
  return minutes < 60 ? `${minutes} min ${seconds % 60} s` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

export interface FileGroup {
  label: string;
  files: Built[];
}

const GROUPS: readonly (readonly [string, readonly Built["kind"][]])[] = [
  ["The book as a PDF", ["book_pdf"]],
  ["One PDF per chapter, appendix and preface", ["chapter_pdf"]],
  ["Chapter Markdown and Word", ["chapter_md", "chapter_docx"]],
  ["The book as LaTeX and Markdown", ["book_tex", "book_md", "bibliography"]],
  ["Copied from the outline's folder", ["preamble", "copyright"]],
  ["Generated pages", ["glossary", "notation", "solutions", "index"]],
  ["Chapter fragments", ["fragment"]],
];

export function fileGroups(files: Built[]): FileGroup[] {
  return GROUPS.map(([label, kinds]) => ({ label, files: files.filter((file) => kinds.includes(file.kind)) })).filter((group) => group.files.length);
}

export function totalSize(files: Built[]): number {
  return files.reduce((sum, file) => sum + file.size, 0);
}

// What the run found, one line per step that ran and each of its findings under it.
export function findings(assembly: Assembly): string[] {
  return assembly.steps
    .filter((step) => step.state !== "pending")
    .flatMap((step) => [`${STEP_MARKS[step.state].icon} ${step.title}: ${step.summary || STEP_MARKS[step.state].words}`, ...step.lines.map((line) => `    ${line}`)]);
}
