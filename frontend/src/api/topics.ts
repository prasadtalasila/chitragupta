import { getPayload } from "@/api/client";
import type { TopicGraph } from "@/api/generated/api/topic-graph";
import validateGraph from "@/api/generated/api/topic-graph.validate.js";
import type { DossierDiscoverPayload } from "@/api/generated/draft/dossier/discover";
import validateUse from "@/api/generated/draft/dossier/discover.validate.js";
import type { DiscoverPayload } from "@/api/generated/corpus/discover";
import validateDiscover from "@/api/generated/corpus/discover.validate.js";

export type Ask = Readonly<Record<string, string | readonly string[] | undefined>>;

// A list repeats its key, as every read route takes it: a label may hold a comma.
export function asked(path: string, ask: Ask): string {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(ask)) {
    for (const one of typeof value === "string" ? [value] : (value ?? [])) params.append(name, one);
  }
  const text = params.toString();
  return text ? `${path}?${text}` : path;
}

export function getTopicGraph(origins?: string): Promise<TopicGraph> {
  return getPayload(asked("/api/corpus/discover/graph", { origins }), validateGraph);
}

export function discover(ask: Ask): Promise<DiscoverPayload> {
  return getPayload(asked("/api/corpus/discover", ask), validateDiscover);
}

export interface DraftUse {
  label: string;
  members: number;
  kept: number;
  rejected: number;
  unused: number;
}

export function getDraftUse(): Promise<DraftUse[]> {
  return getPayload(asked("/api/draft/dossier/discover", { topics: "true" }), validateUse).then((payload) => {
    const found = payload as DossierDiscoverPayload;
    if (found.view !== "topics") throw new Error(`shape: ${found.view}`);
    return found.rows as DraftUse[];
  });
}
