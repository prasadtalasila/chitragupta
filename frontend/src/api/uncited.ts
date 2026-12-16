import { getPayload, postJson } from "@/api/client";
import type { RetrieveSearchPayload } from "@/api/generated/draft/retrieve/search";
import validateSearch from "@/api/generated/draft/retrieve/search.validate.js";
import type { UncitedCardsPayload } from "@/api/generated/review/uncited-cards";
import validateCards from "@/api/generated/review/uncited-cards.validate.js";
import { at } from "@/api/steps";

export function getUncitedCards(draft: string): Promise<UncitedCardsPayload> {
  return getPayload(at("/api/review/uncited-cards", { draft }), validateCards);
}

export async function refileUncited(draft: string): Promise<void> {
  await postJson("/api/review/uncited/refile", { draft });
}

// The read-only search, by passage at the route's default k: here, not in `searchCorpus`, which ships in the initial
// bundle, whose budget has no room for the unit.
export function searchPassages(q: string): Promise<RetrieveSearchPayload> {
  return getPayload(at("/api/draft/retrieve/search", { q, unit: "passage" }), validateSearch);
}
