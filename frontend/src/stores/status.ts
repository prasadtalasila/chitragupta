import { defineStore } from "pinia";
import { markRaw } from "vue";

import { Refusal } from "@/api/client";
import { getLedger } from "@/api/corpus";
import type { LedgerSummary } from "@/api/generated/corpus/ledger";
import type { DossierStatusPayload, DriftEntry } from "@/api/generated/draft/dossier/status";
import { getDrift } from "@/api/landing";
import { loadProblem } from "@/api/problems";

export type Region = "idle" | "loading" | "ready" | "error" | "offline";

function driftOf(payload: DossierStatusPayload): DriftEntry[] {
  return payload.dossiers.filter((entry): entry is DriftEntry => "clean" in entry);
}

// The status bar's two reads, each with its own state; the page counts the core's verdicts and judges none.
export const useStatusStore = defineStore("status", {
  state: () => ({
    summary: null as LedgerSummary | null,
    absent: null as string | null,
    summaryState: "idle" as Region,
    summaryProblem: null as string | null,
    drift: null as DriftEntry[] | null,
    driftState: "idle" as Region,
    driftProblem: null as string | null,
    visited: false,
    driftAsk: null as Promise<void> | null,
    driftAgain: false,
  }),
  getters: {
    drifted: (state): number => (state.drift ?? []).filter((entry) => entry.corpus_available && !entry.clean).length,
  },
  actions: {
    async load(): Promise<void> {
      if (this.summaryState === "idle") await this.refresh();
    },
    // Each visit after the first asks again; the first is the page load's, which the status bar reads.
    async revisit(): Promise<void> {
      const first = !this.visited;
      this.visited = true;
      if (first || this.summaryState === "loading" || this.driftState === "loading") return;
      await this.refresh();
    },
    // The drift last: it re-runs every dossier's queries.
    async refresh(): Promise<void> {
      await this.loadSummary();
      await this.loadDrift();
    },
    async loadSummary(): Promise<void> {
      this.$patch({ summaryState: "loading", summaryProblem: null });
      try {
        const found = await getLedger({});
        if (found.view !== "summary" && found.view !== "no_ledger") throw new Refusal("shape", "/view");
        this.$patch({ summary: found.view === "summary" ? found : null, absent: found.view === "no_ledger" ? found.message : null, summaryState: "ready" });
      } catch (error) {
        this.summaryProblem = loadProblem(error, "list");
        this.summaryState = this.summaryProblem === null ? "offline" : "error";
      }
    },
    // An ask while one is out waits for it, then asks once more: what changed meanwhile is counted.
    async loadDrift(): Promise<void> {
      if (this.driftAsk) {
        this.driftAgain = true;
        return this.driftAsk;
      }
      this.driftAsk = markRaw(this.askDrift());
      return this.driftAsk;
    },
    async askDrift(): Promise<void> {
      do {
        this.$patch({ driftState: "loading", driftProblem: null, driftAgain: false });
        try {
          this.$patch({ drift: driftOf(await getDrift()), driftState: "ready" });
        } catch (error) {
          this.driftProblem = loadProblem(error, "list");
          this.driftState = this.driftProblem === null ? "offline" : "error";
        }
      } while (this.driftAgain);
      this.driftAsk = null;
    },
  },
});
