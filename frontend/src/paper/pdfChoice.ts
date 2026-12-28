import type { PaperPayload } from "@/api/generated/api/paper";

import { nameOf } from "./labels";

// What the text selected in the PDF comes to: only `one` names a passage to pick or ask about.
export type Choice = { state: "nothing" | "looking" | "several" | "none" | "textless" | "changed" | "failed" } | { state: "one"; index: number };

const LINES: Readonly<Record<Exclude<Choice["state"], "one">, string>> = {
  nothing: "Select text in the PDF first",
  looking: "Finding the passage…",
  several: "Select text inside one paragraph",
  none: "This text is not in the parsed paper: copy only",
  textless: "This page has no selectable text",
  changed: "The PDF changed since the last sync: copy only",
  failed: "The passage could not be looked up. Select the text again.",
};

export function lineOf(choice: Choice, payload: PaperPayload): string {
  if (choice.state !== "one") return LINES[choice.state];
  const name = nameOf(payload.passages[choice.index]!, choice.index, payload.passages.length, payload.source);
  return `Matches ${name[0]!.toLowerCase()}${name.slice(1)}`;
}
