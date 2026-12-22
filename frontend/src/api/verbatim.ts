import { getPayload, postJson } from "@/api/client";
import type { VerbatimCardsPayload } from "@/api/generated/review/verbatim-cards";
import validateCards from "@/api/generated/review/verbatim-cards.validate.js";
import { at } from "@/api/steps";

export function getVerbatimCards(draft: string): Promise<VerbatimCardsPayload> {
  return getPayload(at("/api/review/verbatim-cards", { draft }), validateCards);
}

export async function refileVerbatim(draft: string): Promise<void> {
  await postJson("/api/review/verbatim/refile", { draft });
}

export async function runVerbatim(draft: string, formats: readonly string[]): Promise<void> {
  await postJson("/api/review/verbatim/scan/write", { draft, formats });
}
