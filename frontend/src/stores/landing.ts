import { defineStore } from "pinia";

import { getSpecStatus } from "@/api/book";
import { listDrafts } from "@/api/drafts";
import type { BookEntry, SpecBooksPayload } from "@/api/generated/draft/spec/status";
import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import { loadProblem } from "@/api/problems";

import type { Region } from "./status";

// The Continue list's dossier list, in the core's order.
export const useLandingStore = defineStore("landing", {
  state: () => ({
    dossiers: [] as DossierEntry[],
    books: [] as BookEntry[],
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
        const [list, books] = await Promise.all([listDrafts(), getSpecStatus({ all: "true" })]);
        this.$patch({ dossiers: list.dossiers, books: (books as SpecBooksPayload).books, state: "ready" });
      } catch (error) {
        this.problem = loadProblem(error, "list");
        this.state = this.problem === null ? "offline" : "error";
      }
    },
  },
});
