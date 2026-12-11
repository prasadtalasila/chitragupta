import type { CitationEntry } from "@/api/generated/draft/dossier/discover";

import type { DossierFile } from "./links";

export const GO = "border-input hover:bg-accent inline-flex items-center rounded-md border px-2 py-0.5 text-xs whitespace-nowrap";

export function cited(citation: CitationEntry): string {
  return `§${citation.section} · line ${citation.line}`;
}

export function fileOf(path: string): string {
  return path.split("/").pop() as string;
}

export function dossierLabel(file: string): string {
  return file === "rejected.md" ? "Rejected row" : "Evidence block";
}

export function dossierFile(file: string): DossierFile {
  return file as DossierFile;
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
