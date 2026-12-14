import { getPayload } from "@/api/client";
import type { GatePayload } from "@/api/generated/draft/gate";
import validateGate from "@/api/generated/draft/gate.validate.js";
import type { RetentionPayload } from "@/api/generated/review/retention";
import { at } from "@/api/steps";

// Apart from the steps view, so their validators load with the draft screen and not in the initial JS.
export function gate(draft: string): Promise<GatePayload> {
  return getPayload(at("/api/draft/gate", { draft }), validateGate);
}

export function gateBook(book: string): Promise<GatePayload> {
  return getPayload(at("/api/draft/gate", { book }), validateGate);
}

export async function retention(draft: string): Promise<RetentionPayload> {
  const { default: validate } = await import("@/api/generated/review/retention.validate.js");
  return getPayload(at("/api/review/retention", { draft }), validate);
}
