import type { PassageRef } from "@/api/query";
import { getPayload, postJson } from "@/api/client";
import type { QueryCopied } from "@/api/generated/api/query-copied";
import validateCopied from "@/api/generated/api/query-copied.validate.js";
import type { QueryListPayload } from "@/api/generated/draft/query/list";
import validateList from "@/api/generated/draft/query/list.validate.js";
import type { QueryShowPayload } from "@/api/generated/draft/query/show";
import validateShow from "@/api/generated/draft/query/show.validate.js";

// What is on the page, named by reference; `summary` is the id of one the server holds, never its text.
export interface PageBody {
  query: string;
  mode: "keyword" | "semantic";
  collection?: string;
  refs: PassageRef[];
  tab?: string;
  summary?: string;
}

export function listQueries(find: string): Promise<QueryListPayload> {
  return getPayload(`/api/draft/query/list${find ? `?${new URLSearchParams({ find })}` : ""}`, validateList);
}

export function showQuery(id: string): Promise<QueryShowPayload> {
  return getPayload(`/api/draft/query/show?${new URLSearchParams({ id })}`, validateShow);
}

export async function saveQuery(body: PageBody & { k: number; id?: string }): Promise<QueryShowPayload> {
  return (await postJson("/api/draft/query/save", body, validateShow))!;
}

export async function copyQuery(body: PageBody | { id: string }): Promise<string> {
  return ((await postJson("/api/draft/query/copy", body, validateCopied)) as QueryCopied).text;
}

export async function deleteQuery(id: string): Promise<void> {
  await postJson("/api/draft/query/delete", { id });
}
