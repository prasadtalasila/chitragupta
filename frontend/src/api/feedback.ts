import { getPayload, postJson } from "@/api/client";
import type { FeedbackPlaced } from "@/api/generated/api/feedback-placed";
import validatePlaced from "@/api/generated/api/feedback-placed.validate.js";
import type { DossierSectionsPayload } from "@/api/generated/draft/dossier/sections";
import validateSections from "@/api/generated/draft/dossier/sections.validate.js";
import { at } from "@/api/steps";

export async function placeFeedback(draft: string, quotes: Record<string, string>): Promise<FeedbackPlaced> {
  return (await postJson("/api/review/feedback/place", { draft, quotes }, validatePlaced))!;
}

export function getSections(draft: string): Promise<DossierSectionsPayload> {
  return getPayload(at("/api/draft/dossier/sections", { draft }), validateSections);
}
