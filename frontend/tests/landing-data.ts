import { vi } from "vitest";

import type { DossierStatusPayload, DriftEntry } from "@/api/generated/draft/dossier/status";

import { ABSENT, answer, summary } from "./corpus-data";
import { RESTORED } from "./steps-data";
import { FAILING, FAILING_TITLE, PASSING, PASSING_TITLE } from "./draft-dom";

export const OVERVIEW = "sample_dt_overview_2024";
export const SYNC = "sample_dt_sync_2023";

export function drift(name: string, fields: Partial<DriftEntry> = {}): DriftEntry {
  return {
    name,
    dossier: `content/dossiers/${name}`,
    draft: `content/drafts/${name}.md`,
    corpus_available: true,
    recorded: [5, "abc"],
    current: [5, "abc"],
    drifted: false,
    clean: true,
    missing: {},
    unresolved_collections: [],
    renamed: {},
    candidates: [],
    reconsider: [],
    unconsidered: 0,
    ...fields,
  };
}

export const DRIFT: readonly DriftEntry[] = [
  drift("ch-staleness", { draft: PASSING }),
  drift("survey", {
    draft: FAILING,
    clean: false,
    missing: { [SYNC]: ["1. One"] },
    renamed: { [OVERVIEW]: { new: OVERVIEW, same_pdf: true, sections: [] } },
    unresolved_collections: ["twins"],
    candidates: [{ citekey: OVERVIEW, title: "Digital Twins", queries: ["twin"] }, { citekey: SYNC, title: "", queries: ["twin"] }],
  }),
  drift("gone", { draft: null, clean: false, missing: { [SYNC]: [] } }),
  drift("offline", { corpus_available: false, clean: false, missing: { [SYNC]: [] } }),
];

export function driftAnswer(entries: readonly DriftEntry[] = DRIFT): DossierStatusPayload {
  return { verb: "draft dossier status", command: "python -m chitragupta.draft dossier status --all --json", version: "7.7.9", dossiers: [...entries], notes: [] };
}

export const TWO_DAYS_AGO = new Date(Date.now() - 2 * 86_400_000 - 60_000).toISOString();

export const LIST = {
  verb: "draft dossier list",
  command: "python -m chitragupta.draft dossier list --json",
  version: "7.7.9",
  dossiers_dir: "content/dossiers",
  relpath: "content/dossiers",
  dossiers: [
    { name: "twin-basics/ch-staleness", draft_missing: false, draft: PASSING, genre: "tutorial", modified: TWO_DAYS_AGO, folders: ["twin-basics"], title: PASSING_TITLE, style: null },
    { name: "dt-overview/survey", draft_missing: false, draft: FAILING, genre: null, modified: TWO_DAYS_AGO, folders: ["dt-overview"], title: FAILING_TITLE, style: null },
    { name: "gone", draft_missing: true, draft: null, genre: "survey", modified: null, folders: [], title: null, style: null },
  ],
  notes: [],
};

const CONFIRMED = { title: "Create the draft?", text: "It writes.", details: [], choices: null, expect: "e".repeat(64), snapshot: false, action: null, blocked: false };
const CREATED = {
  payload: { verb: "draft dossier init", command: "c", version: "7.7.9", dossier: "content/dossiers/twin", created: [], fingerprinted: true, ledger: "l", style: null, language_set: null, draft_created: "content/drafts/twin.md", figure_conventions: false, stage: null, notes: [] },
  snapshot: null,
  gate: null,
};

export const BOOKS = {
  verb: "draft spec status",
  command: "python -m chitragupta.draft spec status --all --json",
  version: "7.7.9",
  view: "books",
  books: [
    { book: "content/drafts/twin-basics", title: "Digital Twin Basics", state: "signed" },
    { book: "content/drafts/broken", title: null, state: "problems" },
  ],
  notes: [],
};

export const INDEX = { drafts: [{ draft: PASSING, reports: 5, stale: 2, filed_kinds: ["agenda", "coverage", "provenance", "support", "uncited"], stale_kinds: ["agenda", "support"] }, { draft: FAILING, reports: 0, stale: 0, filed_kinds: [], stale_kinds: [] }] };

export interface Plan {
  books?: unknown;
  ledger?: unknown;
  drift?: unknown;
  list?: unknown;
  index?: unknown;
  scope?: { status: number; body: unknown };
  ledgerAt?: (path: string) => unknown;
  init?: { status: number; body: unknown };
  upload?: unknown;
  cards?: unknown;
  restore?: { status: number; body: unknown };
}

type Held = Promise<never>;

// Each route as the server answers it; a value of `never` holds the request, a number answers with that status.
export function landingServer(plan: Plan = {}) {
  const pick = (value: unknown, fallback: unknown) => {
    if (value === "never") return new Promise(() => undefined) as Held;
    if (value === "offline") return Promise.reject(new TypeError("network"));
    if (typeof value === "number") return answer({ detail: "boom" }, value);
    return answer(value ?? fallback);
  };
  const fetcher = vi.fn((path: string) => {
    if (path.startsWith("/api/corpus/ledger") && plan.ledgerAt) return answer(plan.ledgerAt(path));
    if (path === "/api/confirm") return answer(CONFIRMED);
    if (path.startsWith("/api/draft/text?")) return answer({ draft: new URL(path, "http://x").searchParams.get("draft"), text: "# T\n", expect: "e".repeat(64) });
    if (path === "/api/draft/dossier/file") return answer({ draft: "d", name: "scope.md", expect: "f".repeat(64), snapshot: null, agent_bound: false });
    if (path === "/api/draft/dossier/init/draft") return answer(plan.init?.body ?? CREATED, plan.init?.status ?? 200);
    if (path.startsWith("/api/corpus/ledger")) return pick(plan.ledger, { ...summary(), last_synced: TWO_DAYS_AGO });
    if (path.includes("steps=true")) return new Promise(() => undefined);
    if (path.startsWith("/api/draft/dossier/status")) return pick(plan.drift, driftAnswer());
    if (path.startsWith("/api/draft/dossier/list")) return pick(plan.list, LIST);
    if (path === "/api/profile/card/list") return pick(plan.cards, null);
    if (path.startsWith("/api/draft/dossier/backups/upload?")) return pick(plan.upload, null);
    if (path === "/api/draft/dossier/restore/force") return answer(plan.restore?.body ?? RESTORED, plan.restore?.status ?? 200);
    if (path.startsWith("/api/draft/spec/status")) return pick(plan.books, BOOKS);
    if (path === "/api/review/index") return pick(plan.index, INDEX);
    if (path === "/api/agent/scope") return answer(plan.scope?.body ?? { scope: "draft" }, plan.scope?.status ?? 200);
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

export { ABSENT };
