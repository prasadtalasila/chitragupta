import { getPayload } from "@/api/client";
import type { DossierStatusPayload } from "@/api/generated/draft/dossier/status";

export function at(path: string, query: Record<string, string>): string {
  return `${path}?${new URLSearchParams(query)}`;
}

// Its schema holds every status view, so it loads with the first status read and not in the initial JS.
export async function statusValidator() {
  return (await import("@/api/generated/draft/dossier/status.validate.js")).default;
}

export async function getSteps(draft: string): Promise<DossierStatusPayload> {
  return getPayload(at("/api/draft/dossier/status", { draft, steps: "true" }), await statusValidator());
}
