import { defineStore } from "pinia";
import { markRaw } from "vue";

import type { RenderedFiles } from "@/api/generated/api/rendered-files";
import { loadProblem } from "@/api/problems";
import { getRendered } from "@/api/rendered";

import { Flights } from "./flights";

export interface RenderedLoad {
  state: "loading" | "ready" | "error" | "offline";
  files: RenderedFiles | null;
  problem: string | null;
}

// A draft's rendered files, shared by the Render panel and the steps' mark.
export const useRenderedStore = defineStore("rendered", {
  state: () => ({ drafts: {} as Record<string, RenderedLoad>, flights: markRaw(new Flights()) }),
  actions: {
    refresh(draft: string): Promise<void> {
      return this.flights.ask(draft, () => this.load(draft));
    },
    async load(draft: string): Promise<void> {
      const kept = this.drafts[draft]?.files ?? null;
      this.drafts[draft] = { state: "loading", files: kept, problem: null };
      try {
        this.drafts[draft] = { state: "ready", files: await getRendered(draft), problem: null };
      } catch (error) {
        const problem = loadProblem(error, "list");
        this.drafts[draft] = { state: problem === null ? "offline" : "error", files: kept, problem };
      }
    },
  },
});
