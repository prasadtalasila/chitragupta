import { getPayload } from "@/api/client";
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

export function getUsage(citekey: string): Promise<Usage> {
  const ask = new URLSearchParams({ paper: citekey, limit: String(USAGE_LIMIT) });
  return getPayload(`/api/draft/dossier/discover?${ask}`, validateUsage) as Promise<Usage>;
}
