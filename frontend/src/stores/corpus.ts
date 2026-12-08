import { defineStore } from "pinia";

import { getLedger } from "@/api/corpus";
import type { LedgerSummary } from "@/api/generated/corpus/ledger";

// The ledger's summary, which sizes the top bar's search; a finished job forgets it so the next search asks again.
export const useCorpusStore = defineStore("corpus", {
  state: () => ({
    summary: null as LedgerSummary | null,
  }),
  actions: {
    // A summary that cannot be read leaves it unknown.
    async loadSummary(): Promise<void> {
      if (this.summary !== null) return;
      try {
        const found = await getLedger({});
        if (found.view === "summary") this.summary = found;
      } catch {
        this.summary = null;
      }
    },
    forget(): void {
      this.summary = null;
    },
  },
});
