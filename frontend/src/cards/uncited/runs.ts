import { defineStore } from "pinia";

import { Refusal } from "@/api/client";
import { loadProblem } from "@/api/problems";
import { getUncitedCards, refileUncited } from "@/api/uncited";
import { busy, full, later, TRIES } from "@/cards/sources/runs";

const POLLS = 1200;
export const WAITED = "Another re-file of this draft's uncited report is still running; Accept waits for the next save.";
const OFFLINE = "The server is not answering.";

class Waited extends Error {}

// Per draft, so a re-file outlives the view that started it. `finished` moves each time one ends.
export const useUncitedRuns = defineStore("uncited-runs", {
  state: () => ({
    refiling: {} as Record<string, boolean>,
    again: {} as Record<string, boolean>,
    finished: {} as Record<string, number>,
    problems: {} as Record<string, string | null>,
  }),
  actions: {
    // A re-file an earlier page started: waited out, never sent again, since the server would drop the duplicate.
    async following(draft: string): Promise<void> {
      this.refiling[draft] = true;
      for (let polls = 0; polls < POLLS; polls++) {
        await later();
        const found = await getUncitedCards(draft).catch(() => null);
        if (found && !found.refile_running) break;
      }
      this.refiling[draft] = false;
      this.finished[draft] = (this.finished[draft] ?? 0) + 1;
    },
    async refiled(draft: string): Promise<void> {
      for (let tries = 0; ; tries++) {
        try {
          return await refileUncited(draft);
        } catch (error) {
          if (!busy(error) && !full(error)) throw error;
          if (tries >= TRIES) throw full(error) ? error : new Waited(WAITED, { cause: error });
        }
        await later();
      }
    },
    // Never awaited by a save; one asked for while one runs follows it.
    async refile(draft: string): Promise<void> {
      if (this.refiling[draft]) {
        this.again[draft] = true;
        return;
      }
      this.refiling[draft] = true;
      this.problems[draft] = null;
      try {
        await this.refiled(draft);
      } catch (error) {
        this.problems[draft] = error instanceof Waited ? WAITED : error instanceof Refusal ? (loadProblem(error, "list") ?? OFFLINE) : OFFLINE;
      } finally {
        this.refiling[draft] = false;
        this.finished[draft] = (this.finished[draft] ?? 0) + 1;
      }
      if (!this.again[draft]) return;
      this.again[draft] = false;
      await this.refile(draft);
    },
  },
});
