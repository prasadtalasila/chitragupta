import type { Choice } from "@/agent/modelChoice";
import { postJson } from "@/api/client";
import type { RewriteAsked } from "@/api/generated/api/agent-rewrite";
import validateAsked from "@/api/generated/api/agent-rewrite.validate.js";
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
