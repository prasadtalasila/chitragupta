import { defineStore } from "pinia";
import { markRaw } from "vue";

import { loadProblem } from "@/api/problems";
import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { getSteps } from "@/api/steps";

export type StepsState = "loading" | "ready" | "error" | "offline";

export interface StepsLoad {
  state: StepsState;
  entry: StepsEntry | null;
  problem: string | null;
}

// The steps view per draft, as `dossier status --steps` reports it: the page decides no state of its own.
export const useStepsStore = defineStore("steps", {
  state: () => ({ drafts: {} as Record<string, StepsLoad>, flights: markRaw(new Map<string, Promise<void>>()) }),
  actions: {
    refresh(draft: string): Promise<void> {
      if (!this.flights.has(draft)) this.flights.set(draft, this.load(draft).finally(() => this.flights.delete(draft)));
      return this.flights.get(draft)!;
    },
    async load(draft: string): Promise<void> {
      const kept = this.drafts[draft];
      this.drafts[draft] = { state: "loading", entry: kept?.entry ?? null, problem: null };
      try {
        const entry = (await getSteps(draft)).dossiers[0] as StepsEntry;
        this.drafts[draft] = { state: "ready", entry, problem: null };
      } catch (error) {
        const problem = loadProblem(error, "list");
        this.drafts[draft] = { ...this.drafts[draft]!, state: problem === null ? "offline" : "error", problem };
      }
    },
  },
});
