import { defineStore } from "pinia";
import { markRaw } from "vue";

import type { RenderedFiles } from "@/api/generated/api/rendered-files";
import { loadProblem } from "@/api/problems";
import { getRendered } from "@/api/rendered";

export interface RenderedLoad {
  state: "loading" | "ready" | "error" | "offline";
  files: RenderedFiles | null;
  problem: string | null;
}

// A draft's rendered files, shared by the Render panel and the steps' mark.
export const useRenderedStore = defineStore("rendered", {
  state: () => ({ drafts: {} as Record<string, RenderedLoad>, flights: markRaw(new Map<string, Promise<void>>()) }),
  actions: {
    refresh(draft: string): Promise<void> {
      if (!this.flights.has(draft)) this.flights.set(draft, this.load(draft).finally(() => this.flights.delete(draft)));
      return this.flights.get(draft)!;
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
