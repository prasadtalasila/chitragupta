import { Refusal } from "@/api/client";

export const HINT = "Open the URL printed in the terminal where you ran chitragupta webapp.";
const RETRIED = new Set(["no answer", "503"]);
const DELAYS = [1000, 2000, 4000, 8000];

// The first four fall inside the server's 30-second grace, so a short drop keeps the agent's process.
export function retryDelay(attempt: number): number {
  return DELAYS[attempt] ?? 10000;
}

// null: the stream broke or the server is not answering, so try again.
export function problemOf(error: unknown): string | null {
  if (!(error instanceof Refusal) || RETRIED.has(error.code)) return null;
  if (error.code === "no token") return `This page has no token. ${HINT}`;
  if (error.code === "401" || error.code === "403") return `The server refused this page (${error.code}). ${HINT}`;
  if (error.code === "shape") return `The server sent an event this page cannot read (${error.detail}).`;
  return `The agent could not start (${error.code}${error.detail ? `: ${error.detail}` : ""}).`;
}

export function noticeOf(error: unknown): string {
  const refusal = error instanceof Refusal ? error : new Refusal("no answer");
  return refusal.detail || `The webapp could not send that (${refusal.code}).`;
}
