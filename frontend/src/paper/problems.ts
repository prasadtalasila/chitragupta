import { HINT } from "@/agent/problems";
import { Refusal } from "@/api/client";

// null: the server did not answer, which the reader shows as offline.
export function paperProblem(error: unknown): string | null {
  const refusal = error instanceof Refusal ? error : new Refusal((error as Error).message);
  if (refusal.refusal) return refusal.refusal.message;
  if (refusal.code === "no answer") return null;
  if (refusal.code === "no token") return `This page has no token. ${HINT}`;
  if (refusal.code === "401" || refusal.code === "403") return `The server refused this page (${refusal.code}). ${HINT}`;
  if (refusal.code === "shape") return "The server sent a paper this page cannot read.";
  return `The paper could not load (${refusal.code}${refusal.detail ? `: ${refusal.detail}` : ""}).`;
}
