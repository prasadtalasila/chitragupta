import { getPayload } from "@/api/client";
import type { DossierStatusPayload } from "@/api/generated/draft/dossier/status";
import validateStatus from "@/api/generated/draft/dossier/status.validate.js";

export function getDrift(): Promise<DossierStatusPayload> {
  return getPayload("/api/draft/dossier/status?all=true", validateStatus);
}
