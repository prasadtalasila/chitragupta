import { getPayload } from "@/api/client";
import type { LedgerPayload, LedgerRow } from "@/api/generated/corpus/ledger";
import validateLedger from "@/api/generated/corpus/ledger.validate.js";
import type { FiguresPayload } from "@/api/generated/draft/figures";
import validateFigures from "@/api/generated/draft/figures.validate.js";
import type { TldrShowPayload } from "@/api/generated/draft/tldr/show";
import validateTldr from "@/api/generated/draft/tldr/show.validate.js";
import type { ExplorerQuery } from "@/explorer/query";

export const QUICK_LIMIT = 5;

function asked(entries: [string, string | null | false][]): string {
  const query = new URLSearchParams();
  for (const [name, value] of entries) if (value) query.set(name, value);
  return query.toString();
}

// The CLI's options one to one; the server matches, sorts and counts, the page only lists.
export function findRows(state: ExplorerQuery): Promise<LedgerPayload> {
  const query = asked([
    ["list", "true"],
    ["find", state.q.trim() || null],
    ["in", state.q.trim() && state.in !== "all" ? state.in : null],
    ["author", state.author],
    ["status", state.status],
    ["collection", state.collection],
    ["sort", state.sort],
    ["desc", state.desc && "true"],
  ]);
  return getPayload(`/api/corpus/ledger?${query}`, validateLedger);
}

export function findGrouped(text: string): Promise<LedgerPayload> {
  const query = asked([["find", text], ["grouped", "true"], ["limit", String(QUICK_LIMIT)]]);
  return getPayload(`/api/corpus/ledger?${query}`, validateLedger);
}

export function getTldr(citekey: string): Promise<TldrShowPayload> {
  return getPayload(`/api/draft/tldr/show?${new URLSearchParams({ citekey })}`, validateTldr);
}

export function getFigures(citekey: string): Promise<FiguresPayload> {
  return getPayload(`/api/draft/figures?${new URLSearchParams({ citekey })}`, validateFigures);
}

// One paper as All papers lists it; null when the ledger has none.
export async function getPaperRow(citekey: string): Promise<LedgerRow | null> {
  const payload = await getPayload(`/api/corpus/ledger?${asked([["citekey", citekey]])}`, validateLedger);
  if (payload.view !== "item") throw new Error(`shape: ${payload.view}`);
  return payload.row;
}
