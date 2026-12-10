import { defineStore } from "pinia";

import { getSpecStatus } from "@/api/book";
import { getReviewIndex } from "@/api/reviewFiles";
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
    listed: "idle" as "idle" | "loading" | "ready" | "failed",
    // Each draft's count of review reports; null until the index answers, and when it does not.
    reviews: null as Record<string, number> | null,
  }),
  getters: {
    drafts: (state): DossierEntry[] => state.dossiers.filter((entry) => entry.draft !== null),
  },
  actions: {
    // The dossier list alone, which the draft links and the draft screen read; Continue's load fills it too.
    async list(): Promise<void> {
      this.listed = "loading";
      try {
        this.dossiers = (await listDrafts()).dossiers;
        this.listed = "ready";
      } catch {
        this.listed = "failed";
      }
    },
    // Lists once; a caller arriving while it lists waits for that same request.
    async ensure(): Promise<void> {
      if (this.listed === "idle") return this.list();
      if (this.listed !== "loading") return;
      await new Promise<void>((done) => {
        const stop = this.$subscribe(() => {
          if (this.listed === "loading") return;
          stop();
          done();
        });
      });
    },
    // A key or path the list does not hold may be newer than the list, so it is read again once.
    async lookup(find: (entries: readonly DossierEntry[]) => string | null): Promise<string | null> {
      const fresh = this.listed === "idle";
      await this.ensure();
      const found = find(this.dossiers);
      if (found !== null || fresh || this.listed !== "ready") return found;
      await this.list();
      return find(this.dossiers);
    },
    async loadReviews(): Promise<void> {
      try {
        this.reviews = Object.fromEntries((await getReviewIndex()).drafts.map((found) => [found.draft, found.reports]));
      } catch {
        this.reviews = null;
      }
    },
    async load(): Promise<void> {
      this.$patch({ state: "loading", problem: null });
      try {
        const [list, books] = await Promise.all([listDrafts(), getSpecStatus({ all: "true" })]);
        this.$patch({ dossiers: list.dossiers, books: (books as SpecBooksPayload).books, state: "ready", listed: "ready" });
      } catch (error) {
        this.problem = loadProblem(error, "list");
        this.state = this.problem === null ? "offline" : "error";
      }
    },
  },
});
