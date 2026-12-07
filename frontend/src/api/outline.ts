import { getPayload } from "@/api/client";
import type { DossierOutlinePayload } from "@/api/generated/draft/dossier/outline";
import validateOutline from "@/api/generated/draft/dossier/outline.validate.js";
import type { RetrieveEvidencePayload } from "@/api/generated/draft/retrieve/evidence";
import validateEvidence from "@/api/generated/draft/retrieve/evidence.validate.js";
import type { RetrieveSearchPayload } from "@/api/generated/draft/retrieve/search";
import validateSearch from "@/api/generated/draft/retrieve/search.validate.js";
import { at } from "@/api/steps";

export function getOutline(draft: string): Promise<DossierOutlinePayload> {
  return getPayload(at("/api/draft/dossier/outline", { draft }), validateOutline);
}

export function searchPassages(q: string): Promise<RetrieveSearchPayload> {
  return getPayload(at("/api/draft/retrieve/search", { q, unit: "passage" }), validateSearch);
}

export function retrieveEvidence(query: string, citekey: string): Promise<RetrieveEvidencePayload> {
  return getPayload(at("/api/draft/retrieve/evidence", { query, citekey }), validateEvidence);
}
