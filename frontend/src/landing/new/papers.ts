import { getLedger } from "@/api/corpus";
import type { LedgerRow } from "@/api/generated/corpus/ledger";

export const SHOWN = 20;

export interface CollectionRow {
  slug: string;
  display: string;
  papers: number;
  parsed: number;
}

export async function listCollections(): Promise<CollectionRow[]> {
  const answer = await getLedger({ collections: true });
  return answer.view === "collections" ? answer.collections : [];
}

export async function findPapers(text: string): Promise<LedgerRow[]> {
  const answer = await getLedger({ list: true, find: text });
  return answer.view === "items" ? answer.rows.slice(0, SHOWN) : [];
}
