import { defineStore } from "pinia";

import { Refusal } from "@/api/client";
import { OFFLINE, writeProblem } from "@/api/problems";
import { getUncitedCards, refileUncited } from "@/api/uncited";
import { patiently, polled } from "@/cards/runs";

export const WAITED = "Another re-file of this draft's uncited report is still running; Accept waits for the next save.";

// Per draft, so a re-file outlives the view that started it. `finished` moves each time one ends.
export const useUncitedRuns = defineStore("uncited-runs", {
  state: () => ({
    refiling: {} as Record<string, boolean>,
    again: {} as Record<string, boolean>,
    finished: {} as Record<string, number>,
    // The one that just ended was another page's: a report it leaves stale is still this page's to re-file.
    followed: {} as Record<string, boolean>,
    problems: {} as Record<string, string | null>,
  }),
  actions: {
    // A re-file an earlier page started: waited out, never sent again, since the server would drop the duplicate.
    async following(draft: string): Promise<void> {
      this.refiling[draft] = true;
      await polled(() => getUncitedCards(draft), (found) => !found.refile_running);
      this.followed[draft] = true;
      this.refiling[draft] = false;
      this.finished[draft] = (this.finished[draft] ?? 0) + 1;
      await this.next(draft);
    },
    // The re-file a save asked for while the last one ran.
    async next(draft: string): Promise<void> {
      if (!this.again[draft]) return;
      this.again[draft] = false;
      await this.refile(draft);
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
        await patiently(() => refileUncited(draft), () => true, WAITED);
      } catch (error) {
        this.problems[draft] = error instanceof Refusal ? writeProblem(error) : OFFLINE;
      } finally {
        this.followed[draft] = false;
        this.refiling[draft] = false;
        this.finished[draft] = (this.finished[draft] ?? 0) + 1;
      }
      await this.next(draft);
    },
  },
});
