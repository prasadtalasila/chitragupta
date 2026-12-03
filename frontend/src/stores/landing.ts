import { defineStore } from "pinia";

import { listDrafts } from "@/api/drafts";
import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import { loadProblem } from "@/api/problems";

import type { Region } from "./status";

// The Continue list's dossier list, in the core's order.
export const useLandingStore = defineStore("landing", {
  state: () => ({
    dossiers: [] as DossierEntry[],
    state: "idle" as Region,
    problem: null as string | null,
  }),
  getters: {
    drafts: (state): DossierEntry[] => state.dossiers.filter((entry) => entry.draft !== null),
  },
  actions: {
    async load(): Promise<void> {
      this.$patch({ state: "loading", problem: null });
      try {
        this.$patch({ dossiers: (await listDrafts()).dossiers, state: "ready" });
      } catch (error) {
        this.problem = loadProblem(error, "list");
        this.state = this.problem === null ? "offline" : "error";
      }
    },
  },
});
