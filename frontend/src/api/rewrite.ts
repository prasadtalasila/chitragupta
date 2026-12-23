import type { Choice } from "@/agent/modelChoice";
import { postJson } from "@/api/client";
import type { RewriteAsked } from "@/api/generated/api/agent-rewrite";
import validateAsked from "@/api/generated/api/agent-rewrite.validate.js";
import type { RewriteThread } from "@/api/generated/api/agent-rewrite-state";
import validateThreads from "@/api/generated/api/agent-rewrite-state.validate.js";
import type { ClaimSpan } from "@/editor/tracked";

export type RewriteRequest = { action: string } | { instruction: string };

export interface RewritePlace {
  draft: string;
  // The saved file's fingerprint, which the span was read from.
  expect: string;
  span: ClaimSpan;
}

export async function askRewrite(tab: string, place: RewritePlace, request: RewriteRequest, { model, effort }: Choice): Promise<RewriteAsked> {
  return (await postJson("/api/agent/rewrite", { tab, ...place, ...request, ...(model && { model }), ...(effort && { effort }) }, validateAsked))!;
}

// `words`: null for another wording.
export async function refineRewrite(tab: string, id: string, words: string | null, { model, effort }: Choice): Promise<RewriteAsked> {
  return (await postJson("/api/agent/rewrite/refine", { tab, id, words, ...(model && { model }), ...(effort && { effort }) }, validateAsked))!;
}

// Those of `ids` the server still holds.
export async function rewriteState(tab: string, ids: readonly string[]): Promise<RewriteThread[]> {
  return (await postJson("/api/agent/rewrite/state", { tab, ids }, validateThreads))!.threads;
}

export async function forgetRewrites(tab: string, ids: readonly string[]): Promise<void> {
  await postJson("/api/agent/rewrite/forget", { tab, ids });
}
