import { HINT } from "@/agent/problems";
import { Refusal } from "@/api/client";

export type Noun = "paper" | "list" | "file" | "Save";

// The one place that words a server's silence.
export const OFFLINE = "The server is not answering.";

// What a pane says when a request fails; null: the server did not answer, which the pane shows as offline. Only a read
// says that its noun could not load.
export function loadProblem(error: unknown, noun: Noun): string | null {
  const refusal = error instanceof Refusal ? error : new Refusal((error as Error).message);
  if (refusal.refusal) return refusal.refusal.message;
  if (refusal.code === "no answer") return null;
  if (refusal.code === "no token") return `This page has no token. ${HINT}`;
  if (refusal.code === "401" || refusal.code === "403") return `The server refused this page (${refusal.code}). ${HINT}`;
  const wrote = noun === "Save" ? noun : refusal.posted ? "request" : null;
  if (refusal.code === "shape") return wrote ? `The server answered the ${wrote} in a form this page cannot read.` : `The server sent a ${noun} this page cannot read.`;
  return `The ${wrote ? `${wrote} failed` : `${noun} could not load`} (${refusal.code}${refusal.detail ? `: ${refusal.detail}` : ""}).`;
}

// The same with the silence of a server in words, for a place that has no offline state of its own.
export function writeProblem(error: unknown, noun: Noun = "list"): string {
  return loadProblem(error, noun) ?? OFFLINE;
}
