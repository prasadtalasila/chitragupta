import { defineStore } from "pinia";

import { postWrite } from "@/api/outputs";
import { writeProblem } from "@/api/problems";
import { writeView } from "@/runs/specs";
import { logged } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

import { checkOf } from "./questions";

export interface CheckRuns {
  running: string | null;
  waiting: string[];
  // Several were asked for at once, and whether they ever were: a check left out then says why.
  several: boolean;
  told: boolean;
  stopped: boolean;
  problems: Record<string, string>;
  // A new one as each run ends, for the page to read the results again.
  ended: { aid: string; several: boolean } | null;
}

// Per draft, so a run outlives the page that started it, and a page that comes back finds it still going.
export const useCheckRuns = defineStore("check-runs", {
  state: () => ({ drafts: {} as Record<string, CheckRuns> }),
  actions: {
    of(draft: string): CheckRuns {
      this.drafts[draft] ??= { running: null, waiting: [], several: false, told: false, stopped: false, problems: {}, ended: null };
      return this.drafts[draft];
    },
    // One at a time; a failure is kept beside its check and the next one runs.
    async run(draft: string, aids: readonly string[], several = false): Promise<void> {
      const mine = this.of(draft);
      if (mine.running !== null) return;
      Object.assign(mine, { waiting: [...aids], several, told: mine.told || several, stopped: false });
      for (let aid = mine.waiting.shift(); aid !== undefined; aid = mine.waiting.shift()) {
        const { label, run } = checkOf(aid)!;
        mine.running = aid;
        delete mine.problems[aid];
        if (several) useShellStore().said = `Running ${label}`;
        const view = writeView(run.replace("POST ", ""));
        try {
          await logged(view.leaf, postWrite(view, { draft }), { open: false });
        } catch (error) {
          mine.problems[aid] = writeProblem(error);
        }
        mine.ended = { aid, several };
      }
      Object.assign(mine, { running: null, several: false });
    },
    // The check under way ends on its own; no other starts.
    stop(draft: string): void {
      Object.assign(this.of(draft), { waiting: [], stopped: true });
    },
  },
});
