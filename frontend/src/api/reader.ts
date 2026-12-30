import { getPayload, postJson } from "@/api/client";
import { confirmed } from "@/api/draftText";
import type { CardWritten } from "@/api/generated/profile/card/knows";
import validateKnows from "@/api/generated/profile/card/knows.validate.js";
import type { BriefPayload, ReaderPayload, Taught } from "@/api/generated/review/reader";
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

export function markKnown(name: string, terms: readonly string[]): Promise<CardWritten> {
  return confirmed("/api/profile/card/knows", { name, terms }, validateKnows);
}

export function moveFindings(draft: string, card: string, to: string): Promise<object> {
  return confirmed("/api/review/reader/move", { draft, card, move_to: to }, validateReader);
}

export async function fileAgenda(draft: string): Promise<void> {
  await postJson("/api/review/agenda", { draft, formats: ["md"] });
}
