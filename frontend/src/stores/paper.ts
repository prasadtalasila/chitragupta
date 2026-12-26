import { defineStore } from "pinia";

import type { PaperPayload } from "@/api/generated/api/paper";
import { getPaper } from "@/api/paper";
import { loadProblem } from "@/api/problems";
import type { Link } from "@/stores/connection";

export type ReaderView = "loading" | "ready" | "empty" | "error" | "offline";

export interface Entry {
  state: "loading" | "ready" | "error" | "offline";
  payload: PaperPayload | null;
  problem: string | null;
}

// The passage at the top of the reader, and how much of it is above.
export interface Place {
  index: number;
  part: number;
}

// Enough for a host to return to recent papers without a request, and a bound on memory: a paper can be 3 MB.
export const KEPT = 4;

export function readerView(entry: Entry | undefined): ReaderView {
  if (entry === undefined) return "loading";
  if (entry.state === "error") return "error";
  if (entry.payload) return entry.payload.passages.length ? "ready" : "empty";
  return entry.state === "offline" ? "offline" : "loading";
}

export function isStale(entry: Entry | undefined, link: Link): boolean {
  return Boolean(entry?.payload) && (link === "offline" || entry?.state === "offline");
}

export const usePaperStore = defineStore("paper", {
  state: () => ({
    entries: {} as Record<string, Entry>,
    order: [] as string[],
    selected: {} as Record<string, number>,
    scrollTop: {} as Record<string, number>,
    // `scrollTop` holds only at the width it was read at: the reader's page, the popup and the panes differ in width.
    place: {} as Record<string, Place>,
    showShort: {} as Record<string, boolean>,
    // Short passages a search match showed, while the rest stay hidden.
    revealed: {} as Record<string, number[]>,
    // The paper the reader shows, whose passages a search marks.
    shown: null as string | null,
  }),
  actions: {
    touch(citekey: string): void {
      this.order = [...this.order.filter((key) => key !== citekey), citekey];
      for (const gone of this.order.splice(0, Math.max(0, this.order.length - KEPT))) {
        delete this.entries[gone];
        delete this.selected[gone];
        delete this.scrollTop[gone];
        delete this.place[gone];
        delete this.showShort[gone];
        delete this.revealed[gone];
      }
    },
    async open(citekey: string): Promise<void> {
      this.shown = citekey;
      const state = this.entries[citekey]?.state;
      if (state === "ready" || state === "loading") return this.touch(citekey);
      await this.retry(citekey);
    },
    // Loaded without showing it, as the explorer's details count a paper's passages.
    async prefetch(citekey: string): Promise<void> {
      const state = this.entries[citekey]?.state;
      if (state === "ready" || state === "loading") return this.touch(citekey);
      await this.retry(citekey);
    },
    async retry(citekey: string): Promise<void> {
      const earlier = this.entries[citekey];
      if (earlier?.state === "loading") return;
      this.entries[citekey] = { state: "loading", payload: earlier?.payload ?? null, problem: null };
      this.touch(citekey);
      let next: Entry;
      try {
        next = { state: "ready", payload: await getPaper(citekey), problem: null };
      } catch (error) {
        const problem = loadProblem(error, "paper");
        next = { state: problem === null ? "offline" : "error", payload: earlier?.payload ?? null, problem };
      }
      if (this.entries[citekey]) this.entries[citekey] = next;
    },
    // After a sync or enrich: the shown paper is read again now, every other on its next look.
    forget(): void {
      const shown = this.shown;
      for (const key of this.order) if (key !== shown) delete this.entries[key];
      this.order = this.order.filter((key) => key === shown);
      if (shown !== null && this.entries[shown]) void this.retry(shown);
    },
    close(citekey: string): void {
      if (this.shown === citekey) this.shown = null;
    },
    select(citekey: string, index: number): void {
      this.selected[citekey] = index;
    },
    setShowShort(citekey: string, show: boolean): void {
      this.showShort[citekey] = show;
    },
    reveal(citekey: string, index: number): void {
      const shown = this.revealed[citekey] ?? [];
      if (!shown.includes(index)) this.revealed[citekey] = [...shown, index];
    },
    remember(citekey: string, top: number, place?: Place): void {
      this.scrollTop[citekey] = top;
      if (place) this.place[citekey] = place;
      else delete this.place[citekey];
    },
  },
});
