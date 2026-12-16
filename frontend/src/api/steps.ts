import { getPayload, type Validator } from "@/api/client";
import type { DossierStatusPayload } from "@/api/generated/draft/dossier/status";

export function at(path: string, query: Record<string, string>): string {
  return `${path}?${new URLSearchParams(query)}`;
}

let loaded: Validator<DossierStatusPayload> | undefined;

// Its schema holds every status view, so it is not in the initial JS. main.ts loads it before the app mounts:
// a status read that has to wait for it changes when the workspace lays out, and CodeMirror and the cards
// then draw too early.
export async function statusValidator(): Promise<Validator<DossierStatusPayload>> {
  return (loaded ??= (await import("@/api/generated/draft/dossier/status.validate.js")).default);
}

export function statusRead(path: string): Promise<DossierStatusPayload> {
  return loaded ? getPayload(path, loaded) : statusValidator().then((found) => getPayload(path, found));
}

export function getSteps(draft: string): Promise<DossierStatusPayload> {
  return statusRead(at("/api/draft/dossier/status", { draft, steps: "true" }));
}
