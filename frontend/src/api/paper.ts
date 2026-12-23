import { getPayload, Refusal } from "@/api/client";
import type { PaperPayload } from "@/api/generated/api/paper";
import validatePaper from "@/api/generated/api/paper.validate.js";
import type { DossierDiscoverPayload, PaperRow } from "@/api/generated/draft/dossier/discover";
import validateUsage from "@/api/generated/draft/dossier/discover.validate.js";

// A query, never a path segment: the core's citekey check sees the key byte for byte.
export function getPaper(citekey: string): Promise<PaperPayload> {
  return getPayload(`/api/paper?${new URLSearchParams({ citekey })}`, validatePaper);
}

export type Usage = Omit<DossierDiscoverPayload, "rows"> & { rows: PaperRow[] };

export const USAGE_LIMIT = 100;

const NONE: Usage = { verb: "draft dossier discover", command: "", version: "", view: "paper", group_by: "paper", filters: { paper: null, title: null, draft: null, topic: null, verdict: null, query: null, group_by: "paper" }, summary: { drafts: 0, papers: 0, kept: 0, rejected: 0, cited: 0, citations: 0 }, rows: [], gaps: [], drafts_read: 0, truncated: false, total: 0, notes: [] };

// A paper no dossier or draft names is refused as not found, which here is an empty answer.
export async function getUsage(citekey: string): Promise<Usage> {
  const ask = new URLSearchParams({ paper: citekey, limit: String(USAGE_LIMIT) });
  try {
    return (await getPayload(`/api/draft/dossier/discover?${ask}`, validateUsage)) as Usage;
  } catch (error) {
    if (error instanceof Refusal && error.refusal?.reason === "not_found") return { ...NONE };
    throw error;
  }
}
