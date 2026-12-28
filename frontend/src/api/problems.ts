import { HINT } from "@/agent/problems";
import { Refusal } from "@/api/client";

type Noun = "paper" | "list" | "file";

// What a pane says when a read fails; null: the server did not answer, which the pane shows as offline.
export function loadProblem(error: unknown, noun: Noun): string | null {
  const refusal = error instanceof Refusal ? error : new Refusal((error as Error).message);
  if (refusal.refusal) return refusal.refusal.message;
  if (refusal.code === "no answer") return null;
  if (refusal.code === "no token") return `This page has no token. ${HINT}`;
  if (refusal.code === "401" || refusal.code === "403") return `The server refused this page (${refusal.code}). ${HINT}`;
  if (refusal.code === "shape") return `The server sent a ${noun} this page cannot read.`;
  return `The ${noun} could not load (${refusal.code}${refusal.detail ? `: ${refusal.detail}` : ""}).`;
}

// What a write that could not run says, the silence of a server included.
export function writeProblem(error: unknown, noun: Noun = "list"): string {
  return loadProblem(error, noun) ?? "The server is not answering.";
}
