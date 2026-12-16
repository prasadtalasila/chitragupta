import type { DossierStatusPayload } from "@/api/generated/draft/dossier/status";
import { statusRead } from "@/api/steps";

export function getDrift(): Promise<DossierStatusPayload> {
  return statusRead("/api/draft/dossier/status?all=true");
}
