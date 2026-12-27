import type { Choice } from "@/agent/modelChoice";
import { getPayload, postJson } from "@/api/client";
import type { SummaryAsked } from "@/api/generated/api/agent-summary";
import validateAsked from "@/api/generated/api/agent-summary.validate.js";
import type { QueryState } from "@/api/generated/api/query-state";
import validateState from "@/api/generated/api/query-state.validate.js";
import type { QueryRunPayload } from "@/api/generated/draft/query/run";
import validateRun from "@/api/generated/draft/query/run.validate.js";

// How the page names a passage: the server reads its text again, so none is ever sent.
export type PassageRef = Pick<QueryRunPayload["papers"][number]["passages"][number], "citekey" | "kind" | "index" | "digest">;

export function runQuery(q: string, semantic: boolean, collection: string | null): Promise<QueryRunPayload> {
  return getPayload(`/api/draft/query/run?${new URLSearchParams({ q, ...(semantic && { semantic: "true" }), ...(collection && { collection }) })}`, validateRun);
}

export function getQueryState(): Promise<QueryState> {
  return getPayload("/api/draft/query/state", validateState);
}

export interface SummaryBody {
  query: string;
  mode: "keyword" | "semantic";
  collection?: string;
  refs: PassageRef[];
  saved?: string;
  words?: number;
}

export async function askSummary(tab: string, body: SummaryBody, { model, effort }: Choice): Promise<SummaryAsked> {
  return (await postJson("/api/agent/summary", { tab, ...body, ...(model && { model }), ...(effort && { effort }) }, validateAsked))!;
}
