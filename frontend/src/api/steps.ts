import { getPayload } from "@/api/client";
import type { DossierStatusPayload } from "@/api/generated/draft/dossier/status";
import validateStatus from "@/api/generated/draft/dossier/status.validate.js";

export function at(path: string, query: Record<string, string>): string {
  return `${path}?${new URLSearchParams(query)}`;
}

export function getSteps(draft: string): Promise<DossierStatusPayload> {
  return getPayload(at("/api/draft/dossier/status", { draft, steps: "true" }), validateStatus);
}
