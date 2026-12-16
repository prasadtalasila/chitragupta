import { getPayload, postJson } from "@/api/client";
import type { SourcesPayload } from "@/api/generated/review/sources";
import validateSources from "@/api/generated/review/sources.validate.js";
import { at } from "@/api/steps";

export function getSources(draft: string): Promise<SourcesPayload> {
  return getPayload(at("/api/review/sources", { draft }), validateSources);
}

export async function recheckSources(draft: string): Promise<void> {
  await postJson("/api/review/provenance/recheck", { draft });
}

export async function runSupport(draft: string, formats: readonly string[]): Promise<void> {
  await postJson("/api/review/support/write", { draft, formats });
}

// The card's click is the person's confirmation: the server's is asked for and the write posted back to back.
async function confirmed(route: string, body: Record<string, unknown>): Promise<object> {
  const { askConfirm, postAuthored } = await import("@/api/authored");
  return (await postAuthored(route, body, (await askConfirm(route, body)).expect)).payload;
}

export function acceptSources(draft: string, ids: readonly string[]): Promise<object> {
  return confirmed("/api/review/agenda/accept", { draft, accept: ids });
}

export function unacceptSources(draft: string, ids: readonly string[]): Promise<object> {
  return confirmed("/api/review/agenda/unaccept", { draft, unaccept: ids });
}
