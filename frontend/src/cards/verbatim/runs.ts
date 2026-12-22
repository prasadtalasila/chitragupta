import { defineStore } from "pinia";

import type { VerbatimCardsPayload } from "@/api/generated/review/verbatim-cards";
import { writeProblem } from "@/api/problems";
import { getVerbatimCards, runVerbatim } from "@/api/verbatim";
import { busy, later, TRIES } from "@/cards/sources/runs";

const POLLS = 1200;
export const WAITED = "Another verbatim check of this draft is still running; the cards update when you save again.";
export const HELD = "A full verbatim run is in progress; accept again when it ends.";

// Per draft, so a full run outlives the editor that started it. `finished` moves each time one ends.
export const useVerbatimRuns = defineStore("verbatim-runs", {
  state: () => ({
    running: {} as Record<string, boolean>,
    finished: {} as Record<string, number>,
    problems: {} as Record<string, string | null>,
    // This page's read of the draft's cards now under way, settled either way.
    asking: {} as Record<string, Promise<void>>,
  }),
  actions: {
    // The cards, once this page's own earlier read of them has answered: the server refuses a second beside it. Null
    // when `wanted` no longer holds by then.
    async read(draft: string, wanted: () => boolean): Promise<VerbatimCardsPayload | null> {
      while (this.asking[draft]) await this.asking[draft];
      if (!wanted()) return null;
      const answer = getVerbatimCards(draft);
      const settled = () => void delete this.asking[draft];
      this.asking[draft] = answer.then(settled, settled);
      return answer;
    },
    // Waits while the cards say a full run is going. False when none was and none has ended since `filed`: only a
    // re-file was in this one's way, and it may be sent again.
    async elsewhere(draft: string, filed: string | null): Promise<boolean> {
      let seen = false;
      for (let polls = 0; polls < POLLS; polls++) {
        await later();
        const found = await this.read(draft, () => true).catch(() => null);
        if (found && !found.scan_running) return seen || found.restatements.run_at !== filed;
        seen ||= found !== null;
      }
      return true;
    },
    ended(draft: string): void {
      this.running[draft] = false;
      this.finished[draft] = (this.finished[draft] ?? 0) + 1;
    },
    // A run an earlier page started: waited out, never sent again.
    async following(draft: string): Promise<void> {
      this.running[draft] = true;
      await this.elsewhere(draft, null);
      this.ended(draft);
    },
    async run(draft: string, filed: string | null, formats: readonly string[]): Promise<void> {
      this.running[draft] = true;
      this.problems[draft] = null;
      for (let tries = 0; ; tries++) {
        try {
          await runVerbatim(draft, formats);
          break;
        } catch (error) {
          this.problems[draft] = busy(error) ? (tries < TRIES ? null : WAITED) : writeProblem(error);
        }
        if (this.problems[draft] || (await this.elsewhere(draft, filed))) break;
      }
      this.ended(draft);
    },
  },
});
