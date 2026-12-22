import { getPayload } from "@/api/client";
import type { CitationsAbsent, CitationsNetwork, CitationsPaper, CitationsPayload } from "@/api/generated/corpus/citations";
import validate from "@/api/generated/corpus/citations.validate.js";

import { type Ask, asked } from "./topics";

async function read<V extends CitationsPayload["view"]>(ask: Ask, ...views: V[]): Promise<Extract<CitationsPayload, { view: V }>> {
  const payload = await getPayload(asked("/api/corpus/citations", ask), validate);
  if (!(views as string[]).includes(payload.view)) throw new Error(`shape: ${payload.view}`);
  return payload as Extract<CitationsPayload, { view: V }>;
}

export function getCitations(ask: Ask): Promise<CitationsAbsent | CitationsNetwork> {
  return read(ask, "no_network", "network");
}

export function getCitationsPaper(paper: string): Promise<CitationsAbsent | CitationsPaper> {
  return read({ paper }, "no_network", "paper");
}
