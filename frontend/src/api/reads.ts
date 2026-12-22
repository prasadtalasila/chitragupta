import { getPayload } from "@/api/client";
import type { GatePayload } from "@/api/generated/draft/gate";
import validateGate from "@/api/generated/draft/gate.validate.js";
import type { AuthorshipPayload } from "@/api/generated/review/authorship";
import { at } from "@/api/steps";

// Apart from the steps view, so their validators load with the draft screen and not in the initial JS.
export function gate(draft: string): Promise<GatePayload> {
  return getPayload(at("/api/draft/gate", { draft }), validateGate);
}

export async function authorship(draft: string): Promise<AuthorshipPayload> {
  const { default: validate } = await import("@/api/generated/review/authorship.validate.js");
  return getPayload(at("/api/review/authorship", { draft }), validate);
}
