import { getPayload } from "@/api/client";
import type { DossierOutlinePayload } from "@/api/generated/draft/dossier/outline";
import validateOutline from "@/api/generated/draft/dossier/outline.validate.js";
import type { GatePayload } from "@/api/generated/draft/gate";
import validateGate from "@/api/generated/draft/gate.validate.js";
import type { SynthesisPayload } from "@/api/generated/review/synthesis";
import validateSynthesis from "@/api/generated/review/synthesis.validate.js";
import { at } from "@/api/steps";

// Apart from the steps view, so their validators load with the draft screen and not in the initial JS.
export function checkOutline(draft: string): Promise<DossierOutlinePayload> {
  return getPayload(at("/api/draft/dossier/outline", { draft, check: "true" }), validateOutline);
}

export function gate(draft: string): Promise<GatePayload> {
  return getPayload(at("/api/draft/gate", { draft }), validateGate);
}

export function gateBook(book: string): Promise<GatePayload> {
  return getPayload(at("/api/draft/gate", { book }), validateGate);
}

export function synthesis(draft: string): Promise<SynthesisPayload> {
  return getPayload(at("/api/review/synthesis", { draft }), validateSynthesis);
}
