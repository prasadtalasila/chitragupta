import { computed, onMounted, reactive, ref } from "vue";

import { getLedger, type LedgerQuery } from "@/api/corpus";
import type { CollectionEntry, LedgerRow } from "@/api/generated/corpus/ledger";
import { writeProblem } from "@/api/problems";

import { type Pick, tooMany } from "./picks";

const PARSED = "parsed";

async function rowsOf(asked: LedgerQuery): Promise<LedgerRow[]> {
  const found = await getLedger({ list: true, ...asked });
  return found.view === "items" ? found.rows : [];
}

export const parsed = (row: LedgerRow) => row.status === PARSED;
export const waiting = (entry: CollectionEntry) => entry.papers - entry.parsed;

// The corpus's collections and papers, for choosing from, and what `picks` makes of them.
export function useLibrary(picks: () => readonly Pick[]) {
  const collections = ref<CollectionEntry[] | null>(null);
  const papers = ref<LedgerRow[]>([]);
  // The papers an asked search found; none was asked for while it is null.
  const matches = ref<LedgerRow[] | null>(null);
  const problem = ref("");
  // Why the newest search failed.
  const unsearched = ref("");
  // By slug, each collection's citekeys, read once: null once they could not be, absent while they are read.
  const members = reactive(new Map<string, string[] | null>());
  const asked = new Set<string>();
  let searched = 0;

  const byKey = computed(() => new Map(papers.value.map((row) => [row.citekey, row])));
  const entryOf = (slug: string | null) => collections.value?.find((each) => each.slug === slug);

  onMounted(async () => {
    try {
      const [listed, rows] = await Promise.all([getLedger({ collections: true }), rowsOf({})]);
      papers.value = rows;
      collections.value = listed.view === "collections" ? listed.collections : [];
    } catch (error) {
      problem.value = writeProblem(error);
    }
  });

  async function search(text: string): Promise<void> {
    const mine = ++searched;
    unsearched.value = "";
    if (!text) {
      matches.value = null;
      return;
    }
    try {
      const rows = await rowsOf({ find: text });
      if (mine === searched) matches.value = rows;
    } catch (error) {
      if (mine === searched) unsearched.value = writeProblem(error);
    }
  }

  async function count(slug: string): Promise<void> {
    if (asked.has(slug)) return;
    asked.add(slug);
    members.set(slug, await rowsOf({ collection: slug }).then((rows) => rows.map((row) => row.citekey), () => null));
  }

  function nameOf(pick: Pick): string {
    if (pick.kind === "collection") return entryOf(pick.slug)?.display ?? pick.name;
    return byKey.value.get(pick.citekey)?.title ?? pick.citekey;
  }

  // Each choice's citekeys: null for one that could not be read, undefined for one still being read.
  const held = computed(() => picks().map((pick) => (pick.kind === "paper" ? [pick.citekey] : pick.slug === null ? null : members.get(pick.slug))));
  const counted = computed(() => {
    const seen = new Map<string, number>();
    for (const key of held.value.flatMap((keys) => keys ?? [])) seen.set(key, (seen.get(key) ?? 0) + 1);
    return { different: seen.size, twice: [...seen.values()].filter((times) => times > 1).length, counting: held.value.includes(undefined), uncounted: held.value.includes(null) };
  });

  function unusable(pick: Pick): string | null {
    if (pick.kind === "paper") {
      const row = byKey.value.get(pick.citekey);
      return !row ? "it is not in the corpus now" : parsed(row) ? null : "it is not parsed yet";
    }
    const entry = entryOf(pick.slug);
    if (!entry) return "the corpus has no single collection of that name now";
    return waiting(entry) ? "some of its papers are not parsed yet" : null;
  }

  // Why the choice cannot be measured. What the corpus holds counts once it is read.
  const blocked = computed(() => {
    const chosen = picks();
    if (!chosen.length) return "Choose a collection or a paper first.";
    const many = tooMany(chosen);
    if (many || !collections.value) return many;
    const bad = chosen.find((pick) => unusable(pick));
    return bad ? `Remove ${nameOf(bad)}: ${unusable(bad)}.` : null;
  });

  return { collections, papers, matches, problem, unsearched, search, count, nameOf, entryOf, counted, blocked };
}
