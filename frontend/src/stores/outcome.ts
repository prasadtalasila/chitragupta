import { defineStore } from "pinia";

import type { GatePayload } from "@/api/generated/draft/gate";
import { loadProblem } from "@/api/problems";

import { OFFLINE } from "./console";

export interface Outcome {
  state: "ok" | "failed" | "refused";
  // The core's sentence, or a refusal in the server's words.
  text: string;
  // The fingerprint of the draft on disk that the result is about: another text's result is never shown.
  expect: string;
  time: number;
  // Its console entry.
  entry: number | null;
  unknown: readonly { line: number; citekey: string }[];
}

// The last run's result per draft, for the line under its toolbar.
export const useOutcomeStore = defineStore("outcome", {
  state: () => ({ last: {} as Record<string, Outcome> }),
  actions: {
    say(draft: string, outcome: Omit<Outcome, "time">): void {
      this.last[draft] = { ...outcome, time: Date.now() };
    },
    // After a corpus job: a result may have been about papers it added or removed.
    forget(): void {
      this.last = {};
    },
    // A check of the one draft. `problem` says why no citekey can be checked, so nothing passes under it.
    // `wrote`: what the write it followed says, which is all there is to say where the check passes. What failed comes
    // first, as a narrow line is cut off; it ends on its citekey, so a mark parts the two.
    check(draft: string, { files, problem }: GatePayload, expect: string, entry: number, wrote?: string): void {
      const file = files[0]!;
      const ok = file.ok && !problem;
      const checked = [problem, file.said].filter(Boolean).join(" ");
      this.say(draft, { state: ok ? "ok" : "failed", text: !wrote ? checked : ok ? wrote : `${checked} · ${wrote}`, expect, entry, unknown: file.unknown });
    },
    refused(draft: string, error: unknown, expect: string, entry: number): void {
      this.say(draft, { state: "refused", text: loadProblem(error, "list") ?? OFFLINE, expect, entry, unknown: [] });
    },
  },
});
