import { getPayload } from "@/api/client";
import type { DossierStatusPayload } from "@/api/generated/draft/dossier/status";
import { statusValidator } from "@/api/steps";

export async function getDrift(): Promise<DossierStatusPayload> {
  return getPayload("/api/draft/dossier/status?all=true", await statusValidator());
}
