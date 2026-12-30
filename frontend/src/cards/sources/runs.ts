import { defineStore } from "pinia";

import { Refusal } from "@/api/client";
import type { SourcesPayload } from "@/api/generated/review/sources";
import { loadProblem } from "@/api/problems";
import { getSources, recheckSources, runSupport } from "@/api/sources";

export const POLL = 3000;
const POLLS = 1200;
// A re-check asked again this many times while one runs elsewhere, about ten minutes.
export const TRIES = 200;
export const WAITED = "Another provenance check of this draft is still running; the cards update when you save again.";
const OFFLINE = "The server is not answering.";
// The server dropped this request because the same one is still running: it is running, not failed.
const BUSY = /already (being produced|running)/;

// Every slot was taken by other commands: this one never ran, and may be sent again.
const FULL = /^The queue of slow commands is full/;

const says = (error: unknown, words: RegExp) => error instanceof Refusal && words.test(error.refusal?.message ?? "");
export const busy = (error: unknown) => says(error, BUSY);
export const full = (error: unknown) => says(error, FULL);
export const later = () => new Promise((done) => setTimeout(done, POLL));

// A slow read, asked again while the same one runs elsewhere or the queue of slow commands is full. Null once `wanted`
// no longer holds; `waited` is what is said when it never got its turn.
export async function patiently<T>(ask: () => Promise<T>, wanted: () => boolean, waited: string): Promise<T | null> {
  for (let tries = 0; wanted(); tries++) {
    try {
      return await ask();
    } catch (error) {
      if (!busy(error) && (!full(error) || tries >= TRIES)) throw error;
      if (tries >= TRIES) throw new Refusal("conflict", "", { reason: "conflict", message: waited, exit_code: 1 });
    }
    await later();
  }
  return null;
}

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
    // Asks again until `moved` holds: another tab's or the CLI's run of the same command is ending on its own.
    async until(draft: string, moved: (found: SourcesPayload) => boolean): Promise<void> {
      for (let polls = 0; polls < POLLS; polls++) {
        await later();
        const found = await getSources(draft).catch(() => null);
        if (found && moved(found)) return;
      }
    },
    // A run an earlier page started, which the cards say is still going: shown as running here and waited out,
    // never sent again, since the server would drop the duplicate.
    async following(draft: string, flag: "checking" | "running", ended: (found: SourcesPayload) => boolean): Promise<void> {
      this[flag][draft] = true;
      try {
        await this.until(draft, ended);
      } finally {
        this[flag][draft] = false;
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
    // The re-check asked again while one runs elsewhere: busy means wait; any other answer means it ran.
    async rechecked(draft: string): Promise<void> {
      for (let tries = 0; ; tries++) {
        try {
          return await recheckSources(draft);
        } catch (error) {
          if (!busy(error) && !full(error)) throw error;
          if (tries >= TRIES) throw full(error) ? error : new Error(WAITED, { cause: error });
        }
        await later();
      }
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
        await this.rechecked(draft);
        this.checked[draft] = fingerprint;
      } catch (error) {
        this.checkProblems[draft] = error instanceof Refusal ? (loadProblem(error, "list") ?? OFFLINE) : WAITED;
      } finally {
        this.checking[draft] = false;
        this.finished[draft] = (this.finished[draft] ?? 0) + 1;
      }
      const next = this.again[draft];
      if (!next) return;
      this.again[draft] = null;
      await this.recheck(draft, next);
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
