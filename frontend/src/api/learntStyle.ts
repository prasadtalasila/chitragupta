import { getPayload, Refusal } from "@/api/client";
import type { DossierStylePayload } from "@/api/generated/draft/dossier/style";
import validateStyle from "@/api/generated/draft/dossier/style.validate.js";
import type { StyleNotesShowPayload } from "@/api/generated/draft/style-notes/show";
import validateNote from "@/api/generated/draft/style-notes/show.validate.js";
import { at } from "@/api/steps";

// Null: the draft has no learnt style yet.
export async function getLearntStyle(draft: string): Promise<DossierStylePayload | null> {
  try {
    return await getPayload(at("/api/draft/dossier/style", { draft }), validateStyle);
  } catch (error) {
    if (error instanceof Refusal && error.refusal?.reason === "not_found") return null;
    throw error;
  }
}

export function getStyleNote(citekey: string): Promise<StyleNotesShowPayload> {
  return getPayload(at("/api/draft/style-notes/show", { citekey }), validateNote);
}
