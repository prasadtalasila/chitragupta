import type { QueryRunPayload } from "@/api/generated/draft/query/run";

export type Passage = QueryRunPayload["papers"][number]["passages"][number];
export type Paper = QueryRunPayload["papers"][number];

export const NOTHING = "The corpus returned nothing for this query.";
export type Collection = QueryRunPayload["collection"];
export const WINDOWS = "These papers have no numbered passages, so their text cannot be picked.";
export const CHUNKS = "Text without a page could not be matched to a numbered passage, so it cannot be picked.";

export function counted(count: number, noun: string): string {
  return `${count} ${noun}${count === 1 ? "" : "s"}`;
}

export function nothingIn(collection: Collection): string {
  return collection ? `No paper in ${collection.name} answers this query.` : NOTHING;
}

export function passagesOf(papers: readonly Paper[]): Passage[] {
  return papers.flatMap((paper) => paper.passages);
}

export function pickable(papers: readonly Paper[]): boolean {
  return passagesOf(papers).some((passage) => passage.pickable);
}

export function rankedLine(result: Pick<QueryRunPayload, "mode" | "collection" | "reranked" | "papers">): string {
  const papers = `${counted(result.papers.length, "paper")}${result.collection ? ` in ${result.collection.name}` : ""}`;
  if (result.mode === "keyword") return `${papers} · ranked by keywords (BM25) · keywords work better than a question`;
  return `${papers} · ranked by meaning${result.reranked ? ", then reranked" : ""}`;
}

export function unpickable(papers: readonly Paper[]): string[] {
  const kinds = new Set(passagesOf(papers).map((passage) => passage.kind));
  return [...(kinds.has("window") ? [WINDOWS] : []), ...(kinds.has("chunk") ? [CHUNKS] : [])];
}

// The core's own notes, without the indent and tag a terminal shows, then what could not be searched.
export function notesOf(result: Pick<QueryRunPayload, "notes" | "unsearched">): string[] {
  const missing = result.unsearched;
  const unsearched = `${counted(missing, "paper")} could not be searched: ${missing === 1 ? "its" : "their"} parsed text is missing. Run Maintain › Sync and enrich.`;
  return [...result.notes.map((note) => note.replace(/^\s*\[note\]\s*/, "")), ...(missing ? [unsearched] : [])];
}
