import { getPayload } from "@/api/client";
import type { LedgerPayload } from "@/api/generated/corpus/ledger";
import validateLedger from "@/api/generated/corpus/ledger.validate.js";
import type { RetrieveSearchPayload } from "@/api/generated/draft/retrieve/search";
import validateSearch from "@/api/generated/draft/retrieve/search.validate.js";

// The CLI's options, one to one; the core's own precedence decides which view answers.
export interface LedgerQuery {
  list?: boolean;
  status?: string | null;
  collection?: string | null;
  collections?: boolean;
}

export interface SearchQuery {
  q: string;
  k: number;
  chars: number;
  collection: string | null;
}

function queryOf(entries: [string, string | number | boolean | null | undefined][]): string {
  const query = new URLSearchParams();
  for (const [name, value] of entries) if (value !== null && value !== undefined && value !== false) query.set(name, String(value));
  const text = query.toString();
  return text ? `?${text}` : "";
}

export function getLedger(asked: LedgerQuery): Promise<LedgerPayload> {
  const query = queryOf([["list", asked.list], ["status", asked.status], ["collection", asked.collection], ["collections", asked.collections]]);
  return getPayload(`/api/corpus/ledger${query}`, validateLedger);
}

export function searchCorpus(asked: SearchQuery): Promise<RetrieveSearchPayload> {
  const query = queryOf([["q", asked.q], ["k", asked.k], ["chars", asked.chars], ["collection", asked.collection]]);
  return getPayload(`/api/draft/retrieve/search${query}`, validateSearch);
}
