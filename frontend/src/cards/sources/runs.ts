import { defineStore } from "pinia";

import type { SourcesPayload } from "@/api/generated/review/sources";
import { writeProblem } from "@/api/problems";
import { getSources, recheckSources, runSupport } from "@/api/sources";
import { stopCheck } from "@/api/stop";
import { busy, halted, patiently, polled } from "@/cards/runs";

export const WAITED = "Another provenance check of this draft is still running; the cards update when you save again.";

// Per draft, so a re-check or a support run outlives the editor that started it, and a page that comes back finds
// it still running. `finished` moves each time one ends, for the cards to read again.
export const useSourceRuns = defineStore("source-runs", {
  state: () => ({
    checking: {} as Record<string, boolean>,
    running: {} as Record<string, boolean>,
    // The fingerprint of the text a re-check waiting for the running one was asked for.
    again: {} as Record<string, string | null>,
    // The text last re-checked without failing, by fingerprint: another re-check of it would change nothing.
    checked: {} as Record<string, string | null>,
    finished: {} as Record<string, number>,
    problems: {} as Record<string, string | null>,
    // The re-check's own, which a current report answers.
    checkProblems: {} as Record<string, string | null>,
  }),
  actions: {
    // A run an earlier page started, which the cards say is still going: shown as running here and waited out,
    // never sent again, since the server would drop the duplicate.
    async following(draft: string, flag: "checking" | "running", ended: (found: SourcesPayload) => boolean): Promise<void> {
      this[flag][draft] = true;
      try {
        await polled(() => getSources(draft), ended);
      } finally {
        this[flag][draft] = false;
      }
    },
    async settle(draft: string, write: () => Promise<void>, moved: (found: SourcesPayload) => boolean): Promise<void> {
      this.problems[draft] = null;
      try {
        await write();
      } catch (error) {
        if (busy(error)) await polled(() => getSources(draft), moved);
        else if (!halted(error)) this.problems[draft] = writeProblem(error);
      }
      this.finished[draft] = (this.finished[draft] ?? 0) + 1;
    },
    // Never awaited by a save; one asked for while one runs follows it.
    async recheck(draft: string, fingerprint: string): Promise<void> {
      if (this.checking[draft]) {
        this.again[draft] = fingerprint;
        return;
      }
      this.checking[draft] = true;
      this.checkProblems[draft] = null;
      try {
        await patiently(() => recheckSources(draft), () => true, WAITED);
        this.checked[draft] = fingerprint;
      } catch (error) {
        this.checkProblems[draft] = writeProblem(error);
      } finally {
        this.checking[draft] = false;
        this.finished[draft] = (this.finished[draft] ?? 0) + 1;
      }
      const next = this.again[draft];
      if (!next) return;
      this.again[draft] = null;
      await this.recheck(draft, next);
    },
    stop(draft: string): void {
      void stopCheck(draft, "support").catch((error: unknown) => void (this.problems[draft] = writeProblem(error)));
    },
    dismiss(draft: string): void {
      this.problems[draft] = null;
      this.checkProblems[draft] = null;
    },
    async support(draft: string, filed: string | null, formats: readonly string[]): Promise<void> {
      this.running[draft] = true;
      try {
        await this.settle(draft, () => runSupport(draft, formats), (found) => found.support_modified !== filed);
      } finally {
        this.running[draft] = false;
      }
    },
  },
});
