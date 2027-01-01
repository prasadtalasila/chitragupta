import { defineStore } from "pinia";

import type { Payload } from "@/api/commands";
import type { CheckResult } from "@/api/generated/review/results";
import { postWrite } from "@/api/outputs";
import { writeProblem } from "@/api/problems";
import { getResults } from "@/api/results";
import { stopCheck } from "@/api/stop";
import { halted } from "@/cards/runs";
import { writeView } from "@/runs/specs";
import { logged } from "@/stores/console";
import { useShellStore } from "@/stores/shell";
import type { Run } from "@/workspace/catalogue";

import { checkOf } from "./questions";

export interface CheckRuns {
  running: string | null;
  // The run under way was asked for its PDF.
  making: boolean;
  waiting: string[];
  // Several were asked for at once, and whether they ever were: a check left out then says why.
  several: boolean;
  told: boolean;
  // A report a write has put out of date, to file again once the check under way ends.
  pending: { aid: string; run: Run; body: Record<string, unknown> } | null;
  // Those not filed again since.
  behind: Record<string, true>;
  stopped: boolean;
  problems: Record<string, string>;
  // Why a report that was filed has no PDF, in the core's words.
  skipped: Record<string, string>;
  // A new one as each run ends, with the results read after it; null when they could not be read.
  ended: { aid: string; several: boolean; making: boolean; halted: boolean; checks: CheckResult[] | null } | null;
}

// The core's own words for a format it could not render; the run itself did not fail.
function skipped(payload: Payload): string {
  return (payload as unknown as { notes: string[] }).notes
    .filter((note) => /\bpdf\b/i.test(note))
    .map((note) => note.trim())
    .join(" ");
}

// Per draft, so a run outlives the page that started it, and a page that comes back finds it still going.
export const useCheckRuns = defineStore("check-runs", {
  state: () => ({ drafts: {} as Record<string, CheckRuns> }),
  actions: {
    of(draft: string): CheckRuns {
      this.drafts[draft] ??= { running: null, making: false, waiting: [], several: false, told: false, pending: null, behind: {}, stopped: false, problems: {}, skipped: {}, ended: null };
      return this.drafts[draft];
    },
    // The check counts as running until its new result is read, so its old one never shows as the new.
    async post(draft: string, aid: string, run: Run, body: Record<string, unknown>): Promise<Payload> {
      const mine = this.of(draft);
      const { several, making } = mine;
      mine.running = aid;
      delete mine.problems[aid];
      delete mine.skipped[aid];
      const view = writeView(run.replace("POST ", ""));
      let payload: Payload | null = null;
      let ended = false;
      try {
        payload = await logged(view.leaf, postWrite(view, body), { open: false });
        delete mine.behind[aid];
        return payload;
      } catch (error) {
        ended = halted(error);
        if (!ended) mine.problems[aid] = writeProblem(error);
        throw error;
      } finally {
        const checks = await getResults(draft, aid).then((found) => found.checks, () => null);
        const why = payload && making && !checks?.find((each) => each.aid === aid)?.files.pdf ? skipped(payload) : "";
        if (why) mine.skipped[aid] = why;
        mine.ended = { aid, several, making, halted: ended, checks };
      }
    },
    async again(draft: string): Promise<void> {
      const mine = this.of(draft);
      while (mine.pending) {
        const { aid, run, body } = mine.pending;
        Object.assign(mine, { pending: null, making: false });
        mine.behind[aid] = true;
        await this.post(draft, aid, run, body).catch(() => undefined);
      }
    },
    // Never dropped for another run: it waits for that one, whose end files it.
    async refile(draft: string, aid: string, run: Run, body: Record<string, unknown>): Promise<void> {
      const mine = this.of(draft);
      mine.pending = { aid, run, body };
      mine.behind[aid] = true;
      if (mine.running !== null) return;
      mine.several = false;
      await this.again(draft);
      mine.running = null;
    },
    // One run with a form's own options; the caller also gets its answer or its refusal.
    async file(draft: string, aid: string, run: Run, body: Record<string, unknown>): Promise<Payload | null> {
      const mine = this.of(draft);
      if (mine.running !== null) return null;
      Object.assign(mine, { several: false, making: false });
      try {
        return await this.post(draft, aid, run, body);
      } finally {
        await this.again(draft);
        mine.running = null;
      }
    },
    // One at a time; a failure is kept beside its check and the next one runs.
    async run(draft: string, aids: readonly string[], { several = false, making = false } = {}): Promise<void> {
      const mine = this.of(draft);
      if (mine.running !== null) return;
      Object.assign(mine, { waiting: [...aids], several, making, told: mine.told || several, stopped: false });
      for (let aid = mine.waiting.shift(); aid !== undefined; aid = mine.waiting.shift()) {
        const { label, run } = checkOf(aid)!;
        if (several) useShellStore().said = `Running ${label}`;
        // No PDF unless it is asked for: rendering one is most of the wait.
        await this.post(draft, aid, run!, making ? { draft } : { draft, formats: ["md"] }).catch(() => undefined);
        await this.again(draft);
      }
      Object.assign(mine, { running: null, several: false, making: false });
    },
    // The check under way is stopped, and no other starts.
    stop(draft: string): void {
      const mine = this.of(draft);
      Object.assign(mine, { waiting: [], pending: null, stopped: true });
      // Stop shows only while a check runs.
      const aid = mine.running!;
      void stopCheck(draft, aid).catch((error: unknown) => void (mine.problems[aid] = writeProblem(error)));
    },
  },
});
