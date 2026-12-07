import { defineStore } from "pinia";

import { Refusal } from "@/api/client";
import { getLedger } from "@/api/corpus";
import type { CollectionEntry, LedgerPayload, LedgerRow, LedgerSummary } from "@/api/generated/corpus/ledger";
import { loadProblem } from "@/api/problems";
import { countLine } from "@/corpus/labels";
import type { Link } from "@/stores/connection";

export type CorpusView = "loading" | "ready" | "no_ledger" | "empty_ledger" | "empty_list" | "error" | "offline";

type Wanted<V> = Extract<LedgerPayload, { view: V }>;

// A view the request cannot have produced is a payload this page cannot read.
function expectView<V extends LedgerPayload["view"]>(payload: LedgerPayload, views: readonly V[]): Wanted<V> {
  if (!(views as readonly string[]).includes(payload.view)) throw new Refusal("shape", "/view");
  return payload as Wanted<V>;
}

export interface CorpusState {
  rows: LedgerRow[];
  loaded: boolean;
  state: "idle" | "loading" | "ready" | "error" | "offline";
}

// The list shown was loaded earlier and the server is not answering now.
export function isStale(corpus: CorpusState, link: Link): boolean {
  return corpus.loaded && (link === "offline" || corpus.state === "offline");
}

let latest = 0;

export const useCorpusStore = defineStore("corpus", {
  state: () => ({
    summary: null as LedgerSummary | null,
    absent: null as string | null,
    rows: [] as LedgerRow[],
    loaded: false,
    status: null as string | null,
    collection: null as string | null,
    collections: null as CollectionEntry[] | null,
    noCollections: "",
    state: "idle" as CorpusState["state"],
    problem: null as string | null,
    active: 0,
    scrollTop: 0,
    // The ledger list's place while a search shows its hits instead, put back when the search clears.
    snapshot: null as { active: number; scrollTop: number } | null,
  }),
  getters: {
    view(state): CorpusView {
      if (state.state === "error") return "error";
      if (state.absent !== null) return "no_ledger";
      if (state.summary?.total === 0) return "empty_ledger";
      if (!state.loaded) return state.state === "offline" ? "offline" : "loading";
      return state.rows.length ? "ready" : "empty_list";
    },
    busy: (state): boolean => state.state === "loading",
    count: (state): string => (state.summary && state.loaded ? countLine(state.rows.length, state.summary.total) : ""),
    statuses: (state): [string, number][] => Object.entries(state.summary?.counts ?? {}).filter(([, count]) => count > 0),
  },
  actions: {
    async load(): Promise<void> {
      const asked = this.begin();
      await this.settle(asked, async () => {
        const found = expectView(await getLedger({}), ["summary", "no_ledger"]);
        if (asked !== latest) return;
        this.absent = found.view === "no_ledger" ? found.message : null;
        this.summary = found.view === "summary" ? found : null;
        if (found.view === "summary" && found.total > 0) await this.fill(asked);
      });
    },
    // The summary alone, for a screen that shows no ledger list; one that cannot be read leaves it unknown.
    async loadSummary(): Promise<void> {
      if (this.summary !== null) return;
      try {
        const found = await getLedger({});
        if (found.view === "summary") this.summary = found;
      } catch {
        this.summary = null;
      }
    },
    async list(): Promise<void> {
      const asked = this.begin();
      if (this.snapshot) this.snapshot = { active: 0, scrollTop: 0 };
      this.top();
      await this.settle(asked, () => this.fill(asked));
    },
    async fill(asked: number): Promise<void> {
      const found = expectView(await getLedger({ list: true, status: this.status, collection: this.collection }), ["items", "no_ledger"]);
      if (asked !== latest) return;
      this.absent = found.view === "no_ledger" ? found.message : null;
      if (found.view === "items") this.$patch({ rows: found.rows, loaded: true });
    },
    begin(): number {
      this.state = "loading";
      this.problem = null;
      latest += 1;
      return latest;
    },
    // Only the latest request's outcome is shown: a filter changed meanwhile has its own request.
    async settle(asked: number, work: () => Promise<void>): Promise<void> {
      try {
        await work();
        if (asked === latest) this.state = "ready";
      } catch (error) {
        if (asked !== latest) return;
        this.problem = loadProblem(error, "list");
        this.state = this.problem === null ? "offline" : "error";
      }
    },
    retry(): Promise<void> {
      return this.load();
    },
    setStatus(status: string | null): Promise<void> {
      this.status = status;
      return this.list();
    },
    setCollection(collection: string | null): Promise<void> {
      this.collection = collection;
      return this.list();
    },
    clearFilters(): Promise<void> {
      this.$patch({ status: null, collection: null });
      return this.list();
    },
    async loadCollections(): Promise<void> {
      if (this.collections !== null) return;
      try {
        const found = await getLedger({ collections: true });
        if (found.view !== "collections") return;
        this.$patch({ collections: found.collections, noCollections: found.lines[0] ?? "" });
      } catch {
        // Unknown until the next open asks again; the list says why it failed, if it did.
      }
    },
    activate(index: number): void {
      this.active = index;
    },
    remember(top: number): void {
      this.scrollTop = top;
    },
    top(): void {
      this.$patch({ active: 0, scrollTop: 0 });
    },
    snapshotList(): void {
      this.snapshot = { active: this.active, scrollTop: this.scrollTop };
    },
    restoreList(): void {
      if (this.snapshot) this.$patch({ ...this.snapshot, snapshot: null });
    },
  },
});
