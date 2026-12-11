import type { RouteLocationRaw } from "vue-router";

import type { CitationEntry, JudgementEntry } from "@/api/generated/draft/dossier/discover";

import { type DossierFile, dossierLink } from "./links";

export const GO = "border-input hover:bg-accent inline-flex items-center rounded-md border px-2 py-0.5 text-xs whitespace-nowrap";

export function cited(citation: CitationEntry): string {
  return `§${citation.section} · line ${citation.line}`;
}

export function fileOf(path: string): string {
  return path.split("/").pop() as string;
}

const LABELS: Readonly<Record<DossierFile, string>> = { "evidence.md": "Evidence block", "rejected.md": "Rejected row", "retrieval.md": "Retrieval log" };

export function dossierFile(file: string): DossierFile | null {
  return (Object.keys(LABELS) as DossierFile[]).find((known) => known === file) ?? null;
}

export function judgementLinks(draft: string, judgements: readonly JudgementEntry[], citekey: string, usage: string): { label: string; to: RouteLocationRaw }[] {
  return judgements.flatMap((judgement) => {
    const file = dossierFile(judgement.file);
    return file ? [{ label: LABELS[file], to: dossierLink(draft, file, citekey, usage, judgement.line) }] : [];
  });
}

export interface Run<T> {
  draft: string;
  path: string | null | undefined;
  rows: T[];
}

export function runsOf<T extends { draft: string; path?: string | null }>(rows: readonly T[]): Run<T>[] {
  const runs: Run<T>[] = [];
  for (const row of rows) {
    const last = runs.at(-1);
    if (last?.draft === row.draft) last.rows.push(row);
    else runs.push({ draft: row.draft, path: row.path, rows: [row] });
  }
  return runs;
}
