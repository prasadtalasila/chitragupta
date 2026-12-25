import { vi } from "vitest";

import type {
  CollectionEntry,
  LedgerAbsent,
  LedgerCollections,
  LedgerItems,
  LedgerRow,
  LedgerSummary,
} from "@/api/generated/corpus/ledger";
import type { RetrieveSearchPayload, SearchHit } from "@/api/generated/draft/retrieve/search";

export const OVERVIEW = "sample_dt_overview_2024";
export const SYNC = "sample_dt_sync_2023";
export const FACTORY = "sample_dt_factory_2022";
export const ANOMALY = "sample_ml_anomaly_2023";
export const INTEROP = "sample_std_interop_2021";

const ENVELOPE = { verb: "corpus ledger" as const, command: "corpus ledger --json", version: "7.7.9", notes: [] as string[] };

const AUTHORS: Readonly<Record<string, string[]>> = {
  [OVERVIEW]: ["A. Author", "B. Builder"],
  [SYNC]: ["C. Chen", "D. Devi"],
  [FACTORY]: ["E. Eriksen"],
  [ANOMALY]: ["F. Farah", "G. Gupta"],
  [INTEROP]: ["H. Havel", "I. Ismail"],
};

function row(citekey: string, title: string | null, status: string, year: number): LedgerRow {
  return {
    citekey,
    title,
    authors: AUTHORS[citekey] ?? [],
    status,
    failure_kind: status === "parse_failed" ? "deterministic" : null,
    item_type: "article",
    year,
    doi: null,
    pdf_path: null,
    parsed_path: null,
    parse_error: null,
    last_synced: null,
    citable: status === "parsed",
  };
}

export const ROWS: readonly LedgerRow[] = [
  row(OVERVIEW, "Digital Twins: Definitions, Distinctions, and a Short Taxonomy", "parsed", 2024),
  row(SYNC, "State Synchronisation Strategies for Operational Digital Twins", "parsed", 2023),
  row(FACTORY, null, "parsed", 2022),
  row(ANOMALY, "Lightweight Anomaly Detection over Digital-Twin State Streams", "discovered", 2023),
  row(INTEROP, "Interoperability Standards for Industrial Asset Models: a Field Guide", "parse_failed", 2021),
];

export const COLLECTIONS: readonly CollectionEntry[] = [
  { slug: "twins", display: "Digital Twins", papers: 3, parsed: 3 },
  { slug: "twins.operations", display: "Digital Twins / Operations", papers: 2, parsed: 1 },
];

const MEMBERS: Readonly<Record<string, readonly string[]>> = {
  twins: [OVERVIEW, SYNC, FACTORY],
  "twins.operations": [SYNC, FACTORY],
};

export function summary(rows: readonly LedgerRow[] = ROWS): LedgerSummary {
  const counts = { parsed: 0, no_pdf: 0, discovered: 0, parse_failed: 0 } as Record<string, number>;
  for (const found of rows) counts[found.status] = (counts[found.status] ?? 0) + 1;
  return {
    ...ENVELOPE,
    view: "summary",
    ledger: "content/ledger.sqlite",
    bib_file: "papers/bibliography.bib",
    total: rows.length,
    counts,
    failures: { deterministic: 0, transient: 0 },
    last_synced: null,
  };
}

export function items(status: string | null, collection: string | null, rows: readonly LedgerRow[] = ROWS): LedgerItems {
  const kept = rows.filter(
    (found) => (status === null || found.status === status) && (collection === null || MEMBERS[collection]?.includes(found.citekey)),
  );
  return { ...ENVELOPE, view: "items", status, collection, find: null, field: "all", author: null, sort: "citekey", desc: false, rows: kept };
}

export function collections(entries: readonly CollectionEntry[] = COLLECTIONS): LedgerCollections {
  const lines = entries.length ? entries.map((entry) => `  ${entry.slug}  ${entry.display}  ${entry.papers} (${entry.parsed} parsed)`) : ["No collections recorded.", "Collections come from the cg-collections field."];
  return { ...ENVELOPE, view: "collections", lines, collections: [...entries] };
}

export const ABSENT: LedgerAbsent = {
  ...ENVELOPE,
  view: "no_ledger",
  message: "No ledger at content/ledger.sqlite yet. Run `python -m chitragupta.corpus sync` first.",
};

const SEARCHED = { verb: "draft retrieve search" as const, command: "draft retrieve search --json", version: "7.7.9" };

export function hitOf(citekey: string, text: string): SearchHit {
  const title = ROWS.find((found) => found.citekey === citekey)?.title ?? null;
  return { citekey, title, score: 2.5, text, page: null, passage_index: null, figures: null, figures_next: [] };
}

export const HITS: readonly SearchHit[] = [
  hitOf(SYNC, "Two synchronisation strategies keep a twin's state close to its asset's."),
  hitOf(OVERVIEW, "A twin differs from a model in its synchronisation with the asset."),
];

export function searchAnswer(query: string, results: readonly SearchHit[] = [], extra: Partial<RetrieveSearchPayload> = {}): RetrieveSearchPayload {
  return {
    ...SEARCHED,
    query,
    terms: query.toLowerCase().split(/\s+/),
    unit: "document",
    collection: null,
    y_prev_truncated: false,
    missing_parsed: 0,
    without_sidecar: 0,
    results: [...results],
    chars: results.reduce((total, found) => total + found.text.length, 0),
    logged: null,
    log_error: null,
    notes: [],
    ...extra,
  };
}

export interface Corpus {
  rows?: readonly LedgerRow[];
  entries?: readonly CollectionEntry[];
  absent?: boolean;
  hits?: Readonly<Record<string, readonly SearchHit[]>>;
}

// The ledger route as the server answers it, for a corpus of the given rows.
export function ledgerAnswer(path: string, corpus: Corpus = {}): unknown {
  const query = new URL(path, "http://x").searchParams;
  if (path.startsWith("/api/draft/retrieve/search")) return searchAnswer(query.get("q") as string, corpus.hits?.[query.get("q") as string]);
  if (corpus.absent) return ABSENT;
  if (query.get("collections") === "true") return collections(corpus.entries);
  if (query.get("list") === "true") return items(query.get("status"), query.get("collection"), corpus.rows);
  return summary(corpus.rows);
}

export function answer(body: unknown, status = 200) {
  return Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(body) });
}

export function serving(corpus: Corpus = {}) {
  return vi.fn((path: string) => answer(ledgerAnswer(path, corpus)));
}

export function pathsOf(fetcher: { mock: { calls: unknown[][] } }): string[] {
  return fetcher.mock.calls.map((call) => String(call[0]));
}
