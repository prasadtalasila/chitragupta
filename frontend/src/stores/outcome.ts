import { defineStore } from "pinia";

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
  },
});
