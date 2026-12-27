import { vi } from "vitest";

import type { QueryListPayload } from "@/api/generated/draft/query/list";
import type { QueryShowPayload } from "@/api/generated/draft/query/show";
import type { QueryRunPayload } from "@/api/generated/draft/query/run";
import type { ApprovalEvent } from "@/api/generated/webapp/agent-event";

import { answer, collections, COLLECTIONS } from "./corpus-data";

export const SYNC = "sample_dt_sync_2023";
export const OVERVIEW = "sample_dt_overview_2024";
export const FACTORY = "sample_dt_factory_2022";
export const QUERY = "stale twin";

type Passage = QueryRunPayload["papers"][number]["passages"][number];
type Paper = QueryRunPayload["papers"][number];

export function passage(citekey: string, number: number, fields: Partial<Passage> = {}): Passage {
  return { citekey, kind: "passage", index: number + 10, digest: String(number).repeat(64).slice(0, 64), number, text: `Passage ${number}: a stale twin drifts.`, page: number, pickable: true, ...fields };
}

export const PAPERS: Paper[] = [
  { citekey: SYNC, title: "State Synchronisation", year: "2023", passages: [passage(SYNC, 1), passage(SYNC, 2)] },
  { citekey: OVERVIEW, title: "Definitions", year: null, passages: [passage(OVERVIEW, 3)] },
];

export const WINDOWED: Paper = { citekey: FACTORY, title: null, year: "2022", passages: [passage(FACTORY, 4, { kind: "window", page: null, pickable: false })] };

export function queryRun(fields: Partial<QueryRunPayload> = {}): QueryRunPayload {
  return {
    verb: "draft query run",
    command: "python -m chitragupta.draft query run 'stale twin' --json",
    version: "9.37.0",
    notes: [],
    query: QUERY,
    mode: "keyword",
    collection: null,
    terms: ["stale", "twin"],
    reranked: false,
    k: 10,
    papers: PAPERS,
    unsearched: 0,
    reason: null,
    prompt: null,
    saved: null,
    ...fields,
  };
}

export const WORDS = { min: 100, max: 600, step: 50, default: 200 };

export const NO_INDEX = "Semantic search is off: this project has no embedding index. Run Maintain › Sync and enrich with the embed stage.";

export const TWINS = { slug: "twins", name: "Digital Twins" };

function inCollection(slug: string | null): QueryRunPayload["collection"] {
  const found = COLLECTIONS.find((entry) => entry.slug === slug);
  return found ? { slug: found.slug, name: found.display } : null;
}

// A corpus whose `.bib` has collections.
export const FILED: Answers = { "/api/corpus/ledger": (url) => (url.searchParams.get("collections") === "true" ? answer(collections()) : undefined) };

type Answers = Record<string, (url: URL, body: Record<string, unknown> | null) => unknown>;

// Each route by its path's last name under /api/draft/query/; any other request never answers.
export function queryServer(routes: Answers = {}) {
  const plan: Answers = {
    run: (url) => answer(queryRun({ query: url.searchParams.get("q")!, mode: url.searchParams.get("semantic") === "true" ? "semantic" : "keyword", collection: inCollection(url.searchParams.get("collection")) })),
    "/api/corpus/ledger": (url) => (url.searchParams.get("collections") === "true" ? answer(collections([])) : undefined),
    state: () => answer({ available: true, reason: null, summary_words: WORDS }),
    ...routes,
  };
  const fetcher = vi.fn((path: string, init?: RequestInit) => {
    const url = new URL(path, "http://x");
    const name = url.pathname.startsWith("/api/draft/query/") ? url.pathname.slice("/api/draft/query/".length) : url.pathname;
    return plan[name]?.(url, init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : null) ?? new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

export function sent(fetcher: { mock: { calls: unknown[][] } }, name: string): string[] {
  return fetcher.mock.calls.map((call) => String(call[0])).filter((path) => path.startsWith(`/api/draft/query/${name}`));
}

export function posted(fetcher: { mock: { calls: unknown[][] } }, path: string): Record<string, unknown>[] {
  return fetcher.mock.calls.filter((call) => call[0] === path).map((call) => JSON.parse(String((call[1] as RequestInit).body)) as Record<string, unknown>);
}

export type SavedRow = QueryListPayload["queries"][number];

export function savedRow(id: string, fields: Partial<SavedRow> = {}): SavedRow {
  return { id, query: QUERY, mode: "keyword", collection: null, saved_at: "2026-12-23T10:00:00+01:00", papers: 2, passages: 3, summary: false, changed: false, ...fields };
}

export function savedList(queries: SavedRow[], unreadable: string[] = [], later: string[] = []): QueryListPayload {
  return { verb: "draft query list", command: "python -m chitragupta.draft query list --json", version: "9.37.0", notes: [], find: null, queries, unreadable, later };
}

export function approvalCard(): ApprovalEvent {
  return { kind: "approval", seq: 5, agent: null, request: "r", call: "c", tool: "Bash", subject: "ls", reason: "unlisted", why: "w", card: "c", answers: ["once", "deny"], draft: null, bind: null, last_lines: [] };
}

export const SAVED_ID = "20261223-stale-twin-0a1b2c";

type Saved = QueryShowPayload;

export function savedSummary(fields: Partial<NonNullable<Saved["summary"]>> = {}): NonNullable<Saved["summary"]> {
  const given = [{ citekey: SYNC, kind: "passage" as const, index: 11, digest: "1".repeat(64) }];
  return { text: `Twins drift [@${SYNC}].`, written: "2026-12-23T10:05:00+01:00", harness: "claude", model: null, given, check: { words: 2, limit: 200, too_long: false, unknown: [] }, ...fields };
}

export function savedQuery(fields: Partial<Saved> = {}): Saved {
  return {
    verb: "draft query show",
    command: `python -m chitragupta.draft query show ${SAVED_ID} --json`,
    version: "9.37.0",
    notes: [],
    id: SAVED_ID,
    query: QUERY,
    mode: "keyword",
    collection: null,
    terms: ["stale", "twin"],
    k: 10,
    reranked: false,
    saved_at: "2026-12-23T10:00:00+01:00",
    papers: PAPERS,
    summary: null,
    changed: false,
    copied: null,
    ...fields,
  };
}

export function gone(message: string): unknown {
  return answer({ refusal: { reason: "not_found", message, exit_code: 1 } }, 404);
}
