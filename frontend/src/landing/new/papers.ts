import { getLedger } from "@/api/corpus";
import type { LedgerItems, LedgerRow } from "@/api/generated/corpus/ledger";

export const SHOWN = 20;

export interface CollectionRow {
  slug: string;
  display: string;
  papers: number;
  parsed: number;
}

// A collection's size is the ledger's own count; its parsed members are counted by listing them.
export async function listCollections(): Promise<CollectionRow[]> {
  const answer = await getLedger({ collections: true });
  if (answer.view !== "collections") return [];
  return Promise.all(
    answer.collections.map(async ({ slug, display, papers }) => {
      const parsed = await getLedger({ list: true, collection: slug, status: "parsed" });
      return { slug, display, papers, parsed: (parsed as LedgerItems).rows.length };
    }),
  );
}

export async function findPapers(text: string): Promise<LedgerRow[]> {
  const answer = await getLedger({ list: true, find: text });
  return answer.view === "items" ? answer.rows.slice(0, SHOWN) : [];
}
