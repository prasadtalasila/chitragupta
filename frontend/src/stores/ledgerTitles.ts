import { defineStore } from "pinia";

import { getLedger } from "@/api/corpus";

// One unfiltered `corpus ledger --list` read, on the first Read: the corpus store's rows are filtered. A key it
// does not hold is named by itself. `keys` are those the core calls citable, as the gate does: parsed, still in the bib.
export const useLedgerTitlesStore = defineStore("ledgerTitles", {
  state: () => ({ titles: {} as Record<string, string>, keys: null as Set<string> | null, asked: false }),
  actions: {
    async load(): Promise<void> {
      if (this.asked) return;
      this.asked = true;
      try {
        const found = await getLedger({ list: true });
        const rows = found.view === "items" ? found.rows : [];
        this.titles = Object.fromEntries(rows.flatMap((row) => (row.title ? [[row.citekey, row.title]] : [])));
        this.keys = new Set(rows.flatMap((row) => (row.citable ? [row.citekey] : [])));
      } catch {
        this.asked = false;
      }
    },
    async reload(): Promise<void> {
      if (!this.asked) return;
      this.asked = false;
      await this.load();
    },
  },
});
