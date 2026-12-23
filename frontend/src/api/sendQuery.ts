import { postJson } from "@/api/client";
import type { QuerySent } from "@/api/generated/api/query-sent";
import validateSent from "@/api/generated/api/query-sent.validate.js";
import type { PassageRef } from "@/api/query";

export interface SendBody {
  query: string;
  refs: PassageRef[];
  draft: string;
  heading: string;
  expect: string;
  // False: the answer lists the lines and nothing is written.
  apply: boolean;
}

export async function sendQuery(body: SendBody): Promise<QuerySent> {
  return (await postJson("/api/draft/query/send", body, validateSent))!;
}
