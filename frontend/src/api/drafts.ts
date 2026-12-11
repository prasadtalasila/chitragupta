import { getPayload } from "@/api/client";
import type { DossierListPayload } from "@/api/generated/draft/dossier/list";
import validateList from "@/api/generated/draft/dossier/list.validate.js";
import type { DossierVersionsPayload } from "@/api/generated/draft/dossier/versions";
import validateVersions from "@/api/generated/draft/dossier/versions.validate.js";
import { at } from "@/api/steps";

export function listDrafts(): Promise<DossierListPayload> {
  return getPayload("/api/draft/dossier/list", validateList);
}

export function listVersions(draft: string): Promise<DossierVersionsPayload> {
  return getPayload(at("/api/draft/dossier/versions", { draft }), validateVersions);
}
