import { defineStore } from "pinia";
import { markRaw } from "vue";

import type { SpecPipelinePayload } from "@/api/generated/draft/spec/status";
import { loadProblem } from "@/api/problems";

import { logged } from "./console";
import type { StepsState } from "./steps";

export interface BookLoad {
  state: StepsState;
  pipeline: SpecPipelinePayload | null;
  problem: string | null;
}

// A book's pipeline as `spec status --pipeline` reports it: every stop's state is the core's.
export const useBookStore = defineStore("book", {
  state: () => ({ books: {} as Record<string, BookLoad>, flights: markRaw(new Map<string, Promise<void>>()) }),
  actions: {
    refresh(book: string, asked = false): Promise<void> {
      if (!this.flights.has(book)) this.flights.set(book, this.load(book, asked).finally(() => this.flights.delete(book)));
      return this.flights.get(book)!;
    },
    async load(book: string, asked = false): Promise<void> {
      this.books[book] = { state: "loading", pipeline: this.books[book]?.pipeline ?? null, problem: null };
      try {
        // Loaded here, not at import: the breadcrumb reads this store on every screen, and the validators are large.
        const { getSpecStatus } = await import("@/api/book");
        const read = getSpecStatus({ book, pipeline: "true" });
        const pipeline = (await (asked ? logged("draft spec status", read) : read)) as SpecPipelinePayload;
        this.books[book] = { state: "ready", pipeline, problem: null };
      } catch (error) {
        const problem = loadProblem(error, "list");
        this.books[book] = { ...this.books[book]!, state: problem === null ? "offline" : "error", problem };
      }
    },
  },
});
