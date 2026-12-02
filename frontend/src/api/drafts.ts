import { getPayload } from "@/api/client";
import type { DossierListPayload } from "@/api/generated/draft/dossier/list";
import validateList from "@/api/generated/draft/dossier/list.validate.js";

export function listDrafts(): Promise<DossierListPayload> {
  return getPayload("/api/draft/dossier/list", validateList);
}
