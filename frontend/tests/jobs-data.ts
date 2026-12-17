import { vi } from "vitest";

import type { JobState } from "@/api/jobs";

import { eventStream } from "./helpers";

export const ID = "0123456789abcdef";
export const SYNC_KEY = "sample_dt_sync_2023";
export const OVERVIEW_KEY = "sample_dt_overview_2024";

export function job(overrides: Partial<JobState> = {}): JobState {
  return {
    id: ID,
    verb: "corpus sync",
    subject: null,
    command: "python -m chitragupta.corpus sync --json",
    pid: 42,
    started_at: "2026-12-04T10:00:00+00:00",
    ended_at: null,
    state: "running",
    outcome: null,
    exit_code: null,
    last_id: 0,
    stderr_tail: null,
    ...overrides,
  };
}

export const ENDED = { state: "ended", ended_at: "2026-12-04T10:01:00+00:00" } as const;

const ENVELOPE = { verb: "corpus sync", command: "python -m chitragupta.corpus sync --json", version: "8.2.0" } as const;

export const START = { kind: "start", ...ENVELOPE };

export function syncResult(overrides: Record<string, unknown> = {}) {
  return {
    kind: "result",
    ...ENVELOPE,
    bib_file: "papers/bibliography.bib",
    found: 5,
    parsed: 4,
    failed: 1,
    skipped: 0,
    no_pdf: 0,
    backend_unavailable: 0,
    total_pages: 40,
    parse_elapsed: 1.5,
    workers: 1,
    parser: "pdftotext",
    document_timeout: null,
    low_quality: [],
    timed_out: [],
    no_pdf_reasons: {},
    bib_problems: {},
    failures: { deterministic: 1, transient: 0 },
    stale_count: 1,
    stale_label: "stale",
    remove_stale: false,
    suspicious: false,
    ledger: "content/ledger.sqlite",
    parsed_dir: "content/parsed",
    notes: [],
    ...overrides,
  };
}

const ENRICH = { verb: "enrich", command: "python -m chitragupta.enrich --json", version: "8.2.0" } as const;

export const ENRICH_START = { kind: "start", ...ENRICH };

export function enrichResult() {
  return {
    kind: "result",
    ...ENRICH,
    target: "host",
    for_draft: null,
    bib_file: "papers/bibliography.bib",
    corpus: 5,
    enriched: 5,
    stages: [
      { name: "docling", status: "ok", detail: "done" },
      { name: "embed", status: "skipped", detail: "no model" },
    ],
    errored: [],
    notes: ["one note"],
  };
}

export function refusal(reason: string, message: string, exit_code = 2) {
  return { kind: "refusal", ...ENVELOPE, refusal: { reason, message, exit_code }, notes: [] };
}

export function line(id: number, data: { kind: string; [key: string]: unknown }): string {
  return `id: ${id}\nevent: ${data.kind}\ndata: ${JSON.stringify(data)}\n\n`;
}

export function runner(data: { kind: string; [key: string]: unknown }): string {
  return `event: ${data.kind}\ndata: ${JSON.stringify(data)}\n\n`;
}

export function answer(body: unknown, status = 200) {
  return Promise.resolve({ ok: status < 400, status, json: () => Promise.resolve(body) });
}

export interface JobsPlan {
  current?: JobState | null;
  start?: { body?: unknown; status?: number };
  cancel?: { body?: unknown; status?: number };
  streams?: (string[] | number)[];
  drafts?: unknown;
}

// Each events request takes the next planned stream: chunks, or a status the server refuses with.
export function jobsServer(plan: JobsPlan = {}) {
  const streams = [...(plan.streams ?? [])];
  const fetcher = vi.fn((...args: [string, RequestInit?]) => {
    const [path] = args;
    if (path === "/api/jobs/current") return answer({ job: plan.current ?? null });
    if (path === "/api/corpus/sync" || path === "/api/enrich") return answer(plan.start?.body ?? { job: job() }, plan.start?.status ?? 202);
    if (path.endsWith("/cancel")) return answer(plan.cancel?.body ?? { job: job({ state: "cancelling" }) }, plan.cancel?.status ?? 202);
    if (path.includes("/events")) {
      const next = streams.shift();
      if (next === undefined) return new Promise(() => undefined);
      if (typeof next === "number") return answer({ detail: "no" }, next);
      return Promise.resolve({ ok: true, status: 200, body: eventStream(next) });
    }
    if (path.startsWith("/api/draft/dossier/list")) {
      if (plan.drafts === undefined) return new Promise(() => undefined);
      return typeof plan.drafts === "number" ? answer({ detail: "boom" }, plan.drafts) : answer(plan.drafts);
    }
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

export function calls(fetcher: ReturnType<typeof jobsServer>, path: string) {
  return fetcher.mock.calls.filter(([called]) => called === path || String(called).startsWith(path));
}
