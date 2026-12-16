import { defineStore } from "pinia";

import { Refusal } from "@/api/client";
import type { SourcesPayload } from "@/api/generated/review/sources";
import { loadProblem } from "@/api/problems";
import { getSources, recheckSources, runSupport } from "@/api/sources";

export const POLL = 3000;
const POLLS = 1200;
const OFFLINE = "The server is not answering.";
// The server dropped this request because the same one is still running: it is running, not failed.
const BUSY = /already (being produced|running)/;

const busy = (error: unknown) => error instanceof Refusal && BUSY.test(error.refusal?.message ?? "");
const later = () => new Promise((done) => setTimeout(done, POLL));

// Per draft, so a re-check or a support run outlives the editor that started it, and a page that comes back finds
// it still running. `finished` moves each time one ends, for the cards to read again.
export const useSourceRuns = defineStore("source-runs", {
  state: () => ({
    checking: {} as Record<string, boolean>,
    running: {} as Record<string, boolean>,
    again: {} as Record<string, boolean>,
    finished: {} as Record<string, number>,
    problems: {} as Record<string, string | null>,
  }),
  actions: {
    // Asks again until `moved` holds: another tab's or the CLI's run of the same command is ending on its own.
    async until(draft: string, moved: (found: SourcesPayload) => boolean): Promise<void> {
      for (let polls = 0; polls < POLLS; polls++) {
        await later();
        const found = await getSources(draft).catch(() => null);
        if (found && moved(found)) return;
      }
    },
    async settle(draft: string, write: () => Promise<void>, moved: (found: SourcesPayload) => boolean): Promise<void> {
      this.problems[draft] = null;
      try {
        await write();
      } catch (error) {
        if (busy(error)) await this.until(draft, moved);
        else this.problems[draft] = loadProblem(error, "list") ?? OFFLINE;
      }
      this.finished[draft] = (this.finished[draft] ?? 0) + 1;
    },
    // Never awaited by a save; one asked for while one runs follows it.
    async recheck(draft: string): Promise<void> {
      if (this.checking[draft]) {
        this.again[draft] = true;
        return;
      }
      this.checking[draft] = true;
      await this.settle(draft, () => recheckSources(draft), (found) => found.provenance_report === "current");
      this.checking[draft] = false;
      if (!this.again[draft]) return;
      this.again[draft] = false;
      await this.recheck(draft);
    },
    async support(draft: string, filed: string | null): Promise<void> {
      this.running[draft] = true;
      await this.settle(draft, () => runSupport(draft), (found) => found.support_modified !== filed);
      this.running[draft] = false;
    },
  },
});
