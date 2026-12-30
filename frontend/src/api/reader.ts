import { getPayload, postJson } from "@/api/client";
import { confirmed } from "@/api/draftText";
import type { BriefPayload, MarkedPayload, ReaderPayload, Taught } from "@/api/generated/review/reader";
import validateReader from "@/api/generated/review/reader.validate.js";
import { getReviewFiles } from "@/api/reviewFiles";
import { at } from "@/api/steps";

// Null while no reader has read the draft. The server would refuse such a read, which the browser logs as an error each
// time a draft is opened; it still refuses one whose report goes between the two.
export async function getReading(draft: string): Promise<ReaderPayload | null> {
  const { reports } = await getReviewFiles(draft);
  if (!reports.some(({ kind, json }) => kind === "reader" && json !== null)) return null;
  return (await getPayload(at("/api/review/reader", { draft }), validateReader)) as ReaderPayload;
}

export async function getTaught(draft: string, card: string): Promise<Taught> {
  return ((await getPayload(at("/api/review/reader/brief", { draft, card }), validateReader)) as BriefPayload).taught;
}

export const FORGETS = "/api/review/reader/forgets";

export async function markKnown(draft: string, card: string, finding: string): Promise<MarkedPayload> {
  return (await confirmed("/api/review/reader/knows", { draft, card, knows: finding }, validateReader)) as MarkedPayload;
}

// `word`: the word itself, or the id of a finding, to take back what was marked on that one.
export function forgetKnown(draft: string, card: string, word: string): Promise<object> {
  return confirmed(FORGETS, { draft, card, forgets: word }, validateReader);
}

export async function fileAgenda(draft: string): Promise<void> {
  await postJson("/api/review/agenda", { draft, formats: ["md"] });
}
