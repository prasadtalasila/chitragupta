import { getPayload, postJson } from "@/api/client";
import type { CandidatesPayload } from "@/api/generated/review/candidates";
import validateCandidates from "@/api/generated/review/candidates.validate.js";
import { at } from "@/api/steps";

export function getCandidates(draft: string): Promise<CandidatesPayload> {
  return getPayload(at("/api/review/candidates", { draft }), validateCandidates);
}

// Runs every recorded query again and files the report: half a minute on a large draft.
export async function runCoverage(draft: string): Promise<void> {
  await postJson("/api/review/coverage/write", { draft, formats: ["md"] });
}

// The card's click is the person's confirmation: the server's is asked for and the write posted back to back.
async function confirmed(route: string, body: Record<string, unknown>): Promise<object> {
  const { askConfirm, postAuthored } = await import("@/api/authored");
  return (await postAuthored(route, body, (await askConfirm(route, body)).expect)).payload;
}

export function rejectCandidate(draft: string, citekey: string, reason: string | null): Promise<object> {
  return confirmed("/api/review/coverage/reject", reason ? { draft, reject: citekey, reason } : { draft, reject: citekey });
}

export function unrejectCandidate(draft: string, citekey: string): Promise<object> {
  return confirmed("/api/review/coverage/unreject", { draft, unreject: citekey });
}
