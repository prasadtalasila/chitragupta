import { vi } from "vitest";

import type { BookStatusPayload } from "@/api/generated/draft/book/status";
import type { SpecPipelinePayload } from "@/api/generated/draft/spec/status";

import { answer } from "./corpus-data";
import { dossierList } from "./runs-data";
import type { StepsEntry } from "@/api/generated/draft/dossier/status";

import { FILED, GATE, stepsAnswer, stepsEntry } from "./steps-data";

export const BOOK = "content/drafts/twin-basics";
export const UNIT_DRAFT = "content/drafts/twin-basics/ch-staleness.md";
type StopNext = NonNullable<SpecPipelinePayload["stops"][number]["next"]>;

export function nextOf(rule: StopNext["rule"], said: string, stage: StopNext["stage"], fields: Partial<StopNext> = {}): StopNext {
  return { rule, said, stage, chapter: null, reasons: [], ...fields };
}

export function withNext(found: SpecPipelinePayload, stop: string, next: StopNext | null): SpecPipelinePayload {
  return { ...found, stops: found.stops.map((each) => (each.id === stop ? { ...each, next } : each)) };
}

const ENVELOPE = { verb: "draft spec status" as const, command: "c", version: "7.7.9", notes: [] };

export function pipeline(fields: Partial<SpecPipelinePayload> = {}): SpecPipelinePayload {
  return {
    ...ENVELOPE,
    view: "pipeline",
    book: BOOK,
    title: "Digital Twin Basics",
    spec: { ...ENVELOPE, view: "status", spec: "content/specs/twin-basics/spec.md", title: "Digital Twin Basics", breakdown: { part: 2, chapter: 2 }, recorded: "abc", digest: "abd", chapters: { moved: ["ch-staleness"], gone: ["ch-old"], part_changed: ["ch-vocabulary"] }, state: "changed" },
    units: {
      ...ENVELOPE,
      verb: "draft unit status",
      units: [
        { id: "ch-vocabulary", state: "unwritten", fingerprint: "no dossier", title: "Vocabulary", chapter: "ch-vocabulary", draft: "content/drafts/twin-basics/ch-vocabulary.md" },
        { id: "ch-staleness", state: "accepted", fingerprint: "agrees", title: "Staleness", chapter: "ch-staleness", draft: UNIT_DRAFT },
      ],
      accepted: 1,
      orphaned: [],
      chapters: [
        { id: "ch-vocabulary", title: "Vocabulary", state: "unwritten", units: ["ch-vocabulary"], part: "part-what", part_title: "What a Twin Is", number: "1" },
        { id: "ch-staleness", title: "Staleness", state: "accepted", units: ["ch-staleness"], part: "part-honest", part_title: "Keeping It Honest", number: "2" },
      ],
    },
    stops: [
      { id: "spec", label: "Spec", state: "done", detail: null, next: null },
      { id: "signoff_1", label: "Sign-off 1", state: "changed", detail: "Changed since sign-off: ch-staleness.", next: nextOf("sign-again", "sign the outline again; Staleness changed.", "outline", { reasons: ["No longer in the outline: ch-old"] }) },
      { id: "chapters", label: "Chapters", state: "pending", detail: "1 / 2", next: nextOf("sign-first", "sign the outline first.", "outline") },
      { id: "assemble", label: "Assemble", state: "blocked", detail: "Waits for a signed outline and every unit accepted.", next: nextOf("sign-first", "sign the outline before assembling.", "outline") },
      { id: "signoff_2", label: "Sign-off 2", state: "unrecorded", detail: "Not recorded: reading the assembled book is your own judgement, and no command records it.", next: nextOf("assemble", "assemble the book; there is nothing to read yet.", "assemble") },
    ],
    current: "signoff_1",
    ...fields,
  };
}

const draftOf = (id: string) => `content/drafts/twin-basics/${id}.md`;

const TABLE = [
  ["ch-vocabulary", "Vocabulary", "drafted", "part-what", "Part I: What a Twin Is", "1"],
  ["ch-staleness", "Staleness", "stale", "part-what", "Part I: What a Twin Is", "2"],
  ["ch-sync", "Synchronisation", "accepted", "part-honest", "Part II: Keeping It Honest", "3"],
  ["ch-drift", "Drift", "unwritten", "part-honest", "Part II: Keeping It Honest", "4"],
  ["ch-math", "The Mathematics", "drafted", "appendices", "Appendices", "A"],
  ["ch-intro", "Introduction", "accepted", "front", "Front matter", ""],
] as const;

export function tablePipeline(only: readonly string[] = TABLE.map(([id]) => id)) {
  const held = TABLE.filter(([id]) => only.includes(id));
  const base = pipeline();
  const waiting = held.find(([, , state]) => state !== "accepted");
  const next = waiting ? nextOf("chapter", `the core's own words on ${waiting[1]}.`, "chapters", { chapter: waiting[0] }) : nextOf("all-accepted", "every chapter is accepted.", "assemble");
  return withNext(pipeline({
    units: {
      ...base.units!,
      units: held.map(([id, title, state]) => ({ id, state: state === "stale" ? "stale: draft changed since accepted" : state, fingerprint: "agrees", title, chapter: id, draft: draftOf(id) })),
      accepted: held.filter(([, , state]) => state === "accepted").length,
      chapters: held.map(([id, title, state, part, partTitle, number]) => ({ id, title, state, units: [id], part, part_title: partTitle, number })),
    },
  }), "chapters", next);
}

export const GATED_OK = { path: "p", ok: true, citations: 3, unknown: [], outside: null, said: "All 3 citations are in your corpus." };

export function stepsOf(draft: string, fields: Partial<StepsEntry> = {}): StepsEntry {
  return stepsEntry({ draft, gate: { ...GATED_OK, path: draft }, ...fields });
}

export const SPEC_TEXT = "# Digital Twin Basics\n\n## What a Twin Is {#part-what}\n\n### Vocabulary {#ch-vocabulary}\n";
export const SIGNED_TEXT = "# Digital Twin Basics\n\n## What a Twin Is {#part-what}\n";

export function show(fields: Record<string, unknown> = {}) {
  return {
    ...ENVELOPE,
    verb: "draft spec show",
    view: "tree",
    title: "Digital Twin Basics",
    author: null,
    solutions: "none",
    units: [{ id: "part-what", title: "What a Twin Is", depth: 1 }, { id: "ch-vocabulary", title: "Vocabulary", depth: 2 }, { id: "ch-staleness", title: "Staleness", depth: 2 }],
    unit: null,
    signed_off: null,
    text: SPEC_TEXT,
    digest: "abd123abd123",
    signed: SIGNED_TEXT,
    diff: ["--- signed", "+++ now", "@@ -1,3 +1,5 @@", " # Digital Twin Basics", "+### Vocabulary {#ch-vocabulary}", "-## Old {#part-old}"],
    problems: [],
    ...fields,
  };
}

const WRITTEN = { payload: { ...ENVELOPE, verb: "draft spec write", path: "content/specs/twin-basics/spec.md", digest: "def456def456", state: "changed", notes: [] }, snapshot: null, gate: null };
const ALIGN = {
  ...ENVELOPE,
  verb: "draft spec align",
  spec: "content/specs/twin-basics/spec.md",
  title: "Digital Twin Basics",
  findings: 2,
  notes: [],
  chapters: [
    { id: "ch-vocabulary", title: "Vocabulary", section_described: false, findings: 0 },
    { id: "ch-staleness", title: "Staleness", section_described: true, written: true, draft: UNIT_DRAFT, findings: 2, not_authored: ["Drift"], not_declared: ["Extra"], renamed: [["Old", "New"]], out_of_order: true },
    { id: "ch-sync", title: "Sync", section_described: true, written: true, draft: UNIT_DRAFT, findings: 0, not_authored: [], not_declared: [], renamed: [], out_of_order: false },
    { id: "ch-new", title: "New", section_described: true, written: false, draft: UNIT_DRAFT, findings: 1 },
  ],
};

const CONFIRM = { title: "Sign the outline?", text: "This records that YOU approved outline.", details: [], choices: ["sample_dt_sync_2023", "sample_dt_factory_2022"], expect: "e".repeat(64), snapshot: false, action: null, blocked: false };
const GATED = { path: UNIT_DRAFT, ok: true, citations: 2, unknown: [], outside: null, said: "All 2 citations are in your corpus." };
const SIGNED = { payload: { verb: "draft spec sign", command: "c", version: "1", notes: [], breakdown: { chapter: 2 }, digest: "d1", path: "p", stamped: null }, snapshot: null, gate: null };
const ACCEPTED = { payload: { verb: "draft unit accept", command: "c", version: "1", notes: [], unit: "ch-staleness", input_digest: "d2", path: "p", gate: GATED }, snapshot: null, gate: null };

const CONTRACT = { ...ENVELOPE, verb: "draft unit contract", unit: "ch-vocabulary", kind: "chapter", title: "Vocabulary", ancestors: ["part-what"], ancestor_titles: ["Part I: What a Twin Is"], brief: "Establish the three levels.", sources: [], registries: [], draft: draftOf("ch-vocabulary"), signed_off: true, input_digest: "c0ffee", notes: [] };

export function acceptedMany(units: { unit: string; reason?: string }[]) {
  const rows = units.map(({ unit, reason }) => ({ unit, accepted: !reason, input_digest: reason ? null : `d-${unit}`, sources: [], reason: reason ?? null }));
  return { payload: { ...ENVELOPE, verb: "draft unit accept-many", units: rows, accepted: rows.filter((row) => row.accepted).length, notes: [] }, snapshot: null, gate: null };
}

export const JOB_ID = "0123456789abcdef";
export const STARTED = "2026-12-17T21:41:03+00:00";

export function assembleJob(fields: Record<string, unknown> = {}) {
  return {
    id: JOB_ID,
    verb: "draft book assemble",
    subject: BOOK,
    command: `python -m chitragupta.draft book assemble ${BOOK} --json`,
    pid: 42,
    started_at: STARTED,
    ended_at: null,
    state: "running",
    outcome: null,
    exit_code: null,
    last_id: 0,
    stderr_tail: null,
    ...fields,
  };
}

export type Assembly = NonNullable<BookStatusPayload["assembly"]>;

const STEP_ROWS = [
  ["units", "Outline signed, every chapter accepted", "stops", "2 of 2 chapters accepted, author A. Author"],
  ["registry", "Registry check", "reports", "2 finding(s); read 2 accepted unit(s), skipped 0"],
  ["back_matter", "Registries and back matter", "stops", "glossary.tex, index-terms.json"],
  ["fragments", "Chapter fragments", "stops", "2 of 2 chapters converted"],
  ["compose", "Compose book.tex and book.md", "stops", "7 outline entries placed under 3 parts"],
  ["gate", "Gate on book.tex", "stops", "0 citations, 0 unknown"],
  ["pdf", "Build the PDF and the index", "stops", "312 pages"],
  ["split", "Split the PDF for the Read page", "reports", "2 of 2 cut from book.pdf"],
  ["formats", "Chapter Markdown and Word", "reports", "2 rendered, 0 unchanged since the last assembly, 0 failed"],
  ["scans", "Style check and verbatim scan", "reports", "not selected"],
] as const;

export function assembly(fields: Partial<Assembly> = {}, states: Record<string, Assembly["steps"][number]["state"]> = {}, lines: Record<string, string[]> = {}): Assembly {
  const finished = !fields.state || fields.state === "done";
  return {
    book: BOOK,
    folder: "content/rendered/twin-basics",
    state: "done",
    started: STARTED,
    ended: "2026-12-17T21:47:11+00:00",
    options: { author: null, pdf: true, style: false, verbatim: false },
    steps: STEP_ROWS.map(([id, title, rule, summary], index) => ({
      id,
      number: index + 1,
      title,
      rule,
      state: states[id] ?? (id === "scans" ? "skipped" : id === "registry" ? "warn" : finished ? "ok" : "pending"),
      summary,
      lines: lines[id] ?? (id === "registry" ? ["[term] ch-vocabulary has no ## Glossary in scope.md", "[claim] the same claim is made in two chapters"] : []),
    })),
    stopped_at: null,
    files: [
      { path: "book.pdf", kind: "book_pdf", unit: null, size: 4_300_000, modified: "2026-12-17T21:47:00Z" },
      { path: "pdf/01-ch-vocabulary.pdf", kind: "chapter_pdf", unit: "ch-vocabulary", size: 90_000, modified: "2026-12-17T21:47:05Z" },
      { path: "formats/ch-vocabulary.md", kind: "chapter_md", unit: "ch-vocabulary", size: 900, modified: "2026-12-17T21:47:08Z" },
      { path: "formats/ch-vocabulary.docx", kind: "chapter_docx", unit: "ch-vocabulary", size: 12_000, modified: "2026-12-17T21:47:09Z" },
      { path: "book.tex", kind: "book_tex", unit: null, size: 1_200, modified: "2026-12-17T21:44:00Z" },
      { path: "book.md", kind: "book_md", unit: null, size: 300, modified: "2026-12-17T21:44:00Z" },
      { path: "ch-vocabulary.tex", kind: "fragment", unit: "ch-vocabulary", size: 5_000, modified: "2026-12-17T21:43:00Z" },
    ],
    chapters: [],
    pdf: { path: "book.pdf", pages: 312 },
    ...fields,
  };
}

export interface BookPlan {
  assembly?: unknown;
  job?: unknown;
  start?: unknown;
  steps?: Record<string, StepsEntry>;
  contract?: unknown;
  many?: unknown;
  confirm?: unknown;
  pipeline?: unknown;
  status?: unknown;
  show?: unknown;
  write?: unknown;
  align?: unknown;
}

function pipelineAnswer(plan: BookPlan) {
  if (plan.pipeline === "never") return new Promise(() => undefined);
  if (plan.pipeline === "offline") return Promise.reject(new TypeError("network"));
  if (typeof plan.pipeline === "number") return answer({ detail: "boom" }, plan.pipeline);
  return answer(structuredClone(plan.pipeline ?? pipeline()));
}

function assembleAnswer(path: string, plan: BookPlan) {
  if (path === "/api/jobs/current") return answer({ job: null });
  if (path === "/api/jobs/current?lane=assemble") return plan.job === "offline" ? Promise.reject(new TypeError("network")) : answer({ job: plan.job ?? null });
  if (path.startsWith("/api/draft/book/status") && plan.assembly === "offline") return Promise.reject(new TypeError("network"));
  if (path.startsWith("/api/draft/book/status")) return answer({ ...ENVELOPE, verb: "draft book status", book: BOOK, folder: "content/rendered/twin-basics", assembly: plan.assembly ?? null, notes: [] });
  if (path === "/api/draft/book/assemble") {
    if (typeof plan.start === "number") return answer({ refusal: { reason: "conflict", message: "An assembly is already running in this webapp.", exit_code: 1 } }, plan.start);
    return answer({ job: plan.start ?? assembleJob() }, 202);
  }
  if (path === `/api/jobs/${JOB_ID}/cancel`) return answer({ job: assembleJob({ state: "cancelling" }) }, 202);
  return null;
}

function chapterAnswer(path: string, plan: BookPlan) {
  const asked = new URL(path, "http://x").searchParams;
  if (path.includes("steps=true")) return answer(stepsAnswer(plan.steps?.[asked.get("draft")!] ?? stepsEntry({ draft: UNIT_DRAFT })));
  if (path.startsWith("/api/draft/gate")) return answer({ ...GATE, files: [{ ...GATE.files[0]!, path: asked.get("draft") ?? GATE.files[0]!.path }] });
  if (path.startsWith("/api/draft/unit/contract")) return typeof plan.contract === "number" ? answer({ detail: "boom" }, plan.contract) : answer(plan.contract ?? CONTRACT);
  if (path === "/api/draft/unit/accept-many") return answer(plan.many ?? acceptedMany([{ unit: "ch-vocabulary" }]));
  return assembleAnswer(path, plan);
}

export function bookServer(plan: BookPlan = {}) {
  const fetcher = vi.fn((path: string) => {
    if (path.includes("pipeline=true")) return pipelineAnswer(plan);
    const chapter = chapterAnswer(path, plan);
    if (chapter) return chapter;
    if (path.startsWith("/api/draft/spec/status")) return answer(plan.status ?? pipeline().spec);
    if (path.startsWith("/api/draft/spec/show")) return typeof plan.show === "number" ? answer({ detail: "boom" }, plan.show) : answer(plan.show ?? show());
    if (path.startsWith("/api/draft/spec/align")) return typeof plan.align === "number" ? answer({ detail: "boom" }, plan.align) : answer(plan.align ?? ALIGN);
    if (path === "/api/draft/registry/build") return answer({ ...ENVELOPE, verb: "draft registry build", written: [], accepted: [], skipped: [], index: null, pages: [], notes: [] });
    if (path === "/api/draft/spec/write") return typeof plan.write === "number" ? answer({ refusal: { reason: "conflict", message: "[spec] a problem\n1 problem(s) in /abs/spec.md.", exit_code: 1 } }, plan.write) : answer(plan.write ?? WRITTEN);
    if (path === "/api/draft/dossier/list") return answer(dossierList(["twin-basics/ch-staleness", "twin-basics/ch-vocabulary", "twin-basics/ch-sync", "twin-basics/ch-math", "twin-basics/ch-intro"]));
    if (path === "/api/agent/scope") return answer({ scope: "draft" });
    if (path === "/api/confirm") return answer(plan.confirm ?? CONFIRM);
    if (path === "/api/draft/spec/sign") return answer(SIGNED);
    if (path === "/api/draft/unit/accept") return answer(ACCEPTED);
    if (path === "/api/draft/spec/seed") return answer({ payload: { verb: "draft spec seed", command: "c", version: "1", dry_run: false, chapters: [], notes: [] }, snapshot: null, gate: null });
    if (path === "/api/review/agenda/accept") return answer({ payload: FILED, snapshot: null, gate: null });
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
