import { getPayload, postJson } from "@/api/client";
import { confirmed } from "@/api/draftText";
import type { CardWritten } from "@/api/generated/profile/card/knows";
import validateKnows from "@/api/generated/profile/card/knows.validate.js";
import type { BriefPayload, ReaderPayload, Taught } from "@/api/generated/review/reader";
import validateReader from "@/api/generated/review/reader.validate.js";
import { at } from "@/api/steps";

// Refused as not found while no reader has read the draft.
export async function getReading(draft: string): Promise<ReaderPayload> {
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
