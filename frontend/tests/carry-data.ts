import { vi } from "vitest";

import type { Carried } from "@/api/generated/api/carried";
import type { CarryListed } from "@/api/generated/api/carry-list";
import type { CarryTargets } from "@/api/generated/api/carry-targets";
import type { CarryPayload } from "@/api/generated/draft/carry";

export const SURVEY = "content/drafts/dt-overview/survey.md";
export const CHAPTER = "content/drafts/dt-overview/staleness-chapter.md";
export const TUTORIAL = "content/drafts/dt-overview/staleness-tutorial.md";
export const NOTES = "content/drafts/other-topic/notes.md";
export const TRUST = "content/drafts/dt-overview/trust-chapter.tex";
export const OVERVIEW = "sample_dt_overview_2024";
export const SYNC = "sample_dt_sync_2023";
export const ONE = "1. Introduction";
export const DOSSIER = "content/dossiers/dt-overview/staleness-chapter";
export const TEXT = `## ${ONE}\n\nThe phrase *digital twin* [@${OVERVIEW}].\n\n<!-- figure: figures/sync-loop -->\nThe loop.\n`;

export function targets(fields: Partial<CarryTargets> = {}): CarryTargets {
  return {
    source: SURVEY,
    eligible: true,
    reason: null,
    targets: [
      { draft: CHAPTER, genre: "textbook-chapter", language: "en-GB", headings: ["Chapter 3", "3.1 Motivation", "3.2 Definitions"], unwritten: [{ heading: "Coming next", before: "3.2 Definitions" }, { heading: "Last of all", before: null }], book: null, unit: null, state: null },
      { draft: NOTES, genre: null, language: null, headings: [], unwritten: [], book: null, unit: null, state: null },
    ],
    ineligible: [{ draft: TRUST, reason: "trust-chapter.tex is not a Markdown draft; a carry moves Markdown only." }],
    ...fields,
  };
}

export function plan(fields: Partial<CarryPayload> = {}): CarryPayload {
  return {
    verb: "draft carry",
    command: `python -m chitragupta.draft carry ${SURVEY} ${CHAPTER} --section '${ONE}' --end`,
    version: "9.20.2",
    notes: [],
    source: SURVEY,
    target: CHAPTER,
    kind: "copy",
    applied: false,
    selection: { kind: "section", value: ONE, start: 3, end: 9, snapped: false },
    position: { kind: "end", heading: null, line: 90 },
    text: TEXT,
    citekeys: [
      { citekey: OVERVIEW, evidence: "copied", reopened: true },
      { citekey: SYNC, evidence: "target's", reopened: false },
    ],
    reopened: [{ citekey: OVERVIEW, rows: [`| \`${OVERVIEW}\` | q | off topic |`], reasons: ["off topic"], still_rejected: [] }],
    files: [{ kind: "figure", ref: "figures/sync-loop", action: "shared", target: "figures/sync-loop" }],
    brought: [],
    glossary: ["Digital twin"],
    math: [],
    outline: [],
    writes: [
      { path: `${DOSSIER}/evidence.md`, action: "write" },
      { path: `${DOSSIER}/revisions.md`, action: "append" },
      { path: CHAPTER, action: "write" },
    ],
    choices: [],
    warnings: [],
    left_for_you: [],
    books: [],
    citations: 6,
    expect: { [CHAPTER]: "a".repeat(64) },
    plan_digest: "d".repeat(64),
    carry: null,
    record: null,
    snapshots: [],
    unplaced: [],
    overwritten: [],
    unfinished: [],
    ...fields,
  };
}

export function carried(fields: Partial<Carried> = {}): Carried {
  return { ...plan(), verb: "draft carry", applied: true, carry: "20261214-101500-ab12", record: `${DOSSIER}/carries/20261214-101500-ab12.json`, snapshots: ["001-carry-before-20261214-101500-cd34"], agent_bound: false, ...fields } as Carried;
}

export function listed(fields: Partial<CarryListed> = {}): CarryListed {
  return {
    id: "20261214-101500-ab12",
    at: "2026-12-14T10:15:00",
    kind: "copy",
    source: SURVEY,
    target: CHAPTER,
    selection: { kind: "section", value: ONE, start: 3, end: 9, snapped: false },
    position: { kind: "before", heading: "3.2 Definitions", line: 23 },
    citekeys: [OVERVIEW],
    glossary: ["Digital twin"],
    figures: [],
    snapshots: ["001-carry-before-20261214-101500-cd34"],
    written: [CHAPTER, `${DOSSIER}/evidence.md`],
    created: [],
    choices: [{ choice: "figure already shown", subject: "figures/sync-loop", taken: "drop", default: true, flag: "--on-duplicate-figure", others: ["keep"] }],
    removed_rejected_rows: [`| \`${OVERVIEW}\` | q | off topic |`],
    undoable: true,
    changed: null,
    reason: null,
    readable: true,
    ...fields,
  };
}

export function undone(fields: Record<string, unknown> = {}) {
  return { carry: "20261214-101500-ab12", kind: "copy", source: SURVEY, target: CHAPTER, restored: [CHAPTER], deleted: [`${DOSSIER}/carries/20261214-101500-ab12.json`], snapshots: ["002-undo-carry-before-x"], warnings: [], notes: [], overwritten: [], unplaced: [], command: "webapp: undo carry", agent_bound: false, ...fields };
}

type Answer = { status?: number; body: unknown } | (() => Promise<never>);

export function respond(answer: Answer) {
  if (typeof answer === "function") return answer();
  const status = answer.status ?? 200;
  return Promise.resolve({ ok: status < 300, status, json: () => Promise.resolve(answer.body), blob: () => Promise.resolve(new Blob([String(answer.body)])) });
}

export function conflict(message: string): Answer {
  return { status: 409, body: { verb: "draft carry", command: "c", version: "1", notes: [], refusal: { reason: "conflict", message, exit_code: 1 } } };
}

export function server(routes: Record<string, Answer[]>) {
  const fetcher = vi.fn((path: string) => {
    const key = Object.keys(routes).find((prefix) => path.startsWith(prefix));
    if (!key) return new Promise(() => undefined);
    const queue = routes[key]!;
    return respond(queue.length > 1 ? queue.shift()! : queue[0]!);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

export function bodies(fetcher: ReturnType<typeof vi.fn>, path: string): Record<string, unknown>[] {
  return fetcher.mock.calls.filter(([at]) => at === path).map(([, init]) => JSON.parse(init.body));
}
