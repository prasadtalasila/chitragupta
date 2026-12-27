import { getPayload, postJson } from "@/api/client";
import type { DossierBriefPayload } from "@/api/generated/draft/dossier/brief";
import validateBrief from "@/api/generated/draft/dossier/brief.validate.js";
import type { DossierSectionsPayload } from "@/api/generated/draft/dossier/sections";
import validateSections from "@/api/generated/draft/dossier/sections.validate.js";
import { at } from "@/api/steps";

export function getSections(draft: string): Promise<DossierSectionsPayload> {
  return getPayload(at("/api/draft/dossier/sections", { draft }), validateSections);
}

export async function writeSections(draft: string): Promise<DossierSectionsPayload> {
  return (await postJson("/api/draft/dossier/sections/write", { draft }, validateSections))!;
}

export function getSectionEvidence(draft: string, section: string): Promise<DossierBriefPayload> {
  return getPayload(at("/api/draft/dossier/brief", { draft, section }), validateBrief);
}
