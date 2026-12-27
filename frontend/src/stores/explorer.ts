import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { Refusal } from "@/api/client";
import { getLedger } from "@/api/corpus";
import { findRows } from "@/api/explorer";
import type { CollectionEntry, LedgerItems, LedgerPayload, LedgerRow } from "@/api/generated/corpus/ledger";
import { loadProblem } from "@/api/problems";
import { emptyQuery, type ExplorerQuery, rowsKey } from "@/explorer/query";
import { type Outcome, schedule } from "@/search/schedule";

import { useConsoleStore } from "./console";
import type { Region } from "./status";

// A bound on memory, and enough for a way back to find its rows with no request.
export const KEPT = 5;

export interface Listing {
  rows: LedgerRow[];
  absent: string | null;
}

function listingOf(payload: LedgerPayload): Listing {
  if (payload.view === "no_ledger") return { rows: [], absent: payload.message };
  if (payload.view !== "items") throw new Refusal("shape", "/view");
  return { rows: (payload as LedgerItems).rows, absent: null };
}

// The rows are in the table; printed whole, each one shows its PDF's full path on this machine.
function listed(payload: LedgerPayload): string | undefined {
  if (payload.view !== "items") return undefined;
  const { find, rows } = payload as LedgerItems;
  return `Find: ${find}\nPapers: ${rows.length}`;
}

export const useExplorerStore = defineStore("explorer", () => {
  const query = ref<ExplorerQuery>(emptyQuery());
  const listings = ref<Record<string, Listing>>({});
  const order = ref<string[]>([]);
  const scrollTop = ref<Record<string, number>>({});
  const state = ref<Region>("idle");
  const problem = ref<string | null>(null);
  const key = computed(() => rowsKey(query.value));
  // The last rows delivered stay, dimmed, until the next ones come.
  const last = ref<string | null>(null);
  const listing = computed(() => listings.value[key.value] ?? null);
  const rows = computed(() => (listing.value ?? listings.value[last.value ?? ""])?.rows ?? []);
  const selected = computed(() => rows.value.find((row) => row.citekey === query.value.sel) ?? null);
  // Kept until its listing is evicted: a timer may run the same key again after its answer came.
  const asked = new Map<string, ExplorerQuery>();
  // Lists a finished job may have changed: shown until they are read again.
  const stale = new Set<string>();

  function keep(at: string, found: Listing): void {
    listings.value[at] = found;
    stale.delete(at);
    last.value = at;
    order.value = [...order.value.filter((kept) => kept !== at), at];
    for (const gone of order.value.splice(0, Math.max(0, order.value.length - KEPT))) {
      delete listings.value[gone];
      delete scrollTop.value[gone];
      asked.delete(gone);
    }
  }

  // Only a search the person typed is a run of theirs; the table's own listing is not.
  function log(at: string, outcome: Outcome<LedgerPayload>): void {
    if (!asked.get(at)!.q.trim()) return;
    if (outcome.ok) useConsoleStore().payload(outcome.value, false, listed(outcome.value));
    else useConsoleStore().refused("corpus ledger", outcome.error, false);
  }

  function deliver(at: string, outcome: Outcome<LedgerPayload>): void {
    log(at, outcome);
    try {
      if (!outcome.ok) throw outcome.error;
      keep(at, listingOf(outcome.value));
      state.value = "ready";
    } catch (error) {
      problem.value = loadProblem(error, "list");
      state.value = problem.value === null ? "offline" : "error";
    }
  }

  // One request in flight, the latest waiting one next, and a stale answer dropped (#1338's schedule).
  const lane = schedule((at) => findRows(asked.get(at)!), deliver, () => key.value);

  // Rows for a key the store holds are shown with no request: a way back restores them as they were.
  function show(next: ExplorerQuery): void {
    query.value = next;
    if (listings.value[key.value] && !stale.has(key.value)) {
      state.value = "ready";
      return;
    }
    state.value = "loading";
    problem.value = null;
    asked.set(key.value, { ...next });
    lane.type(key.value);
  }

  function retry(): void {
    delete listings.value[key.value];
    show(query.value);
  }

  function forget(): void {
    order.value.forEach((at) => stale.add(at));
    if (state.value !== "idle") show(query.value);
  }

  function remember(top: number): void {
    scrollTop.value[key.value] = top;
  }

  // Listed once per page load, so the filter row keeps its height and a restored scroll its place.
  const collections = ref<CollectionEntry[] | null>(null);
  async function loadCollections(): Promise<void> {
    if (collections.value !== null) return;
    collections.value = [];
    try {
      const found = await getLedger({ collections: true });
      if (found.view === "collections") collections.value = found.collections;
    } catch {
      collections.value = null;
    }
  }

  return { query, listings, order, scrollTop, state, problem, key, listing, rows, selected, collections, show, retry, forget, remember, loadCollections };
});
