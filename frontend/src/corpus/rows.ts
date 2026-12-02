import type { LedgerRow } from "@/api/generated/corpus/ledger";
import type { SearchHit } from "@/api/generated/draft/retrieve/search";

import { statusWord } from "./labels";

// One row of the Corpus list, from the ledger or from a search: display only, in the order the server sent.
export interface DisplayRow {
  citekey: string;
  title: string | null;
  year: string | null;
  status: string | null;
  snippet: string | null;
}

function yearOf(row: LedgerRow | undefined): string | null {
  return row === undefined || row.year === null ? null : String(row.year);
}

export function fromLedger(row: LedgerRow): DisplayRow {
  return { citekey: row.citekey, title: row.title, year: yearOf(row), status: row.status, snippet: null };
}

// Every hit is a parsed paper, so a hit shows no status.
export function fromHit(hit: SearchHit, row?: LedgerRow): DisplayRow {
  return { citekey: hit.citekey, title: hit.title, year: yearOf(row), status: null, snippet: hit.text };
}

export function headingOf(row: DisplayRow): string {
  return row.title ?? row.citekey;
}

export function detailOf(row: DisplayRow): string {
  const status = row.status === null ? null : statusWord(row.status);
  return [row.citekey, row.year, status].filter((part) => part !== null).join(" · ");
}
