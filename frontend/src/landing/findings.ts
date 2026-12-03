import type { DriftEntry } from "@/api/generated/draft/dossier/status";

function counted(count: number, one: string, many: string): string | null {
  return count ? `${count} ${count === 1 ? one : many}` : null;
}

// Each finding list's length, in the core's words; the verdict is the core's `clean`.
export function findingsLine(entry: DriftEntry): string {
  if (!entry.corpus_available) return "Drift unavailable";
  if (entry.clean) return "No drift";
  return [
    counted(Object.keys(entry.missing).length, "missing citekey", "missing citekeys"),
    counted(Object.keys(entry.renamed).length, "renamed citekey", "renamed citekeys"),
    counted(entry.unresolved_collections.length, "unresolved collection", "unresolved collections"),
    counted(entry.candidates.length, "candidate", "candidates"),
  ]
    .filter(Boolean)
    .join(", ");
}

export function driftedLine(count: number): string {
  return count === 1 ? "1 dossier drifted" : `${count} dossiers drifted`;
}
