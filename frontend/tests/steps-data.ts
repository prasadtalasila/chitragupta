import { vi } from "vitest";

import type { DossierStatusPayload, StepsEntry, StepStage, StepTask } from "@/api/generated/draft/dossier/status";

import { answer, ledgerAnswer, searchAnswer } from "./corpus-data";
import { served } from "./paper-dom";
import { dossierList } from "./runs-data";

export const DRAFT = "content/drafts/dt-overview/survey.md";
export const KEY = "sample_dt_sync_2023";

function task(id: string, state: StepTask["state"], commands: string[] = []): StepTask {
  return { id, label: `Task ${id}`, state, commands, skill_steps: ["1"], evidence: `Evidence for ${id}.` };
}

function stage(id: string, label: string, state: StepStage["state"], tasks: StepTask[], findings: number | null = null, filled = false): StepStage {
  return { id, label, state, filled, commands: [...new Set(tasks.flatMap((found) => found.commands))], findings, tasks };
}

export function stepsEntry(fields: Partial<StepsEntry> = {}): StepsEntry {
  return {
    draft: DRAFT,
    title: "Twins at a glance",
    dossier: "content/dossiers/dt-overview/survey",
    genre: "survey",
    known: true,
    reason: null,
    dossier_missing: false,
    stages: [
      stage("scope", "Scope", "done", [task("open", "done", ["draft dossier init"])]),
      stage("evidence", "Evidence", "done", [task("retrieve", "done", ["draft retrieve search"]), task("cluster", "unrecorded")]),
      stage("outline", "Outline", "not_used", [task("queries", "not_used", ["draft dossier outline", "draft retrieve search"])]),
      stage("draft", "Draft", "current", [task("write", "pending")]),
      stage("check", "Check", "pending", [task("gate", "unknown", ["draft gate"]), task("agenda", "done", ["review agenda"])], 2),
      stage("output", "Output", "pending", [task("stamp", "pending", ["draft dossier stamp"])]),
    ],
    current: "draft",
    drifted: false,
    stage: null,
    skeleton: false,
    language: null,
    reader: null,
    card: null,
    known_words: 0,
    references_heading: null,
    next: null,
    gate: { path: DRAFT, ok: false, citations: 4, unknown: [{ line: 3, citekey: KEY, status: null }], outside: null, said: "1 of 4 citations is not a parsed paper in your corpus: sample_dt_sync_2023" },
    gate_problem: null,
    agenda: {
      path: "content/review/dt-overview/survey.agenda.json",
      filed_at: "2026-12-01T10:00:00",
      older_than_draft: true,
      items: [
        { id: "a", class: "missing-citekey", section: "1. One", citekey: KEY, unattended: true, summary: "A missing citekey", reading: null },
        { id: "b", class: "prose", section: null, citekey: null, unattended: false, summary: "A prose finding", reading: null },
      ],
    },
    ...fields,
  };
}

export function stepsAnswer(entry: StepsEntry = stepsEntry()): DossierStatusPayload {
  const command = `python -m chitragupta.draft dossier status ${DRAFT} --steps --json`;
  return { verb: "draft dossier status", command, version: "7.7.9", dossiers: [entry], notes: [] };
}

const ENVELOPE = { command: "c", version: "7.7.9", notes: [] };

export const OUTLINE = { ...ENVELOPE, verb: "draft dossier outline", outline: "content/dossiers/x/outline.md", check: true, sections: [], problems: [{ heading: "One", problem: "no queries" }] };
export const GATE = { ...ENVELOPE, verb: "draft gate", problem: null, files: [{ path: DRAFT, ok: true, citations: 4, unknown: [], outside: null, said: "All 4 citations are in your corpus." }] };
export const SYNTHESIS = {
  ...ENVELOPE,
  notice: "n",
  aid: "synthesis",
  verb: "review synthesis",
  draft: DRAFT,
  genre: "survey",
  unit: "paragraph",
  unit_source: "scope.md",
  units_total: 5,
  uncited: 1,
  single_source: 2,
  multi_source: 2,
  declared: 0,
  undeclared: 0,
  single_source_pct: 40,
  findings: [{ id: "f", kind: "single_key_run", line: 7, unit: "paragraph", citekeys: [KEY], declared: null, longest_run: 3 }],
  written: {},
};

export const RENDERED = { ...ENVELOPE, verb: "draft render", output: "/p/content/rendered/dt-overview/survey.pdf", format: "pdf", looks: [], notes: ["[pandoc] one warning"] };
export const EVIDENCE = { ...ENVELOPE, verb: "draft evidence", input: DRAFT, path: "/p/content/rendered/dt-overview/survey.evidence.md", said: null };
export const REDLINED = {
  ...ENVELOPE,
  verb: "draft diff",
  header: "Changes since survey.md",
  old: { ref: "1", label: "", date: "", suffix: ".md" },
  new: { ref: "current draft", label: "", date: "", suffix: ".md" },
  words_changed: 4,
  has_changes: true,
  unlogged: [],
  sections: [],
  citekeys_added: [{ key: KEY, section: "1. One" }],
  citekeys_dropped: [],
  figures: null,
  log_entries: [],
  unmatched_log_sections: [],
  hand_edits: false,
  redline: "/p/content/review/dt-overview/survey.diff.pdf",
};

export const DIFFED = { ...REDLINED, report_file: "content/review/dt-overview/survey.diff.md", redline: null };

export interface StepsPlan {
  steps?: unknown;
  outline?: unknown;
  gate?: unknown;
  scope?: { status: number; body: unknown };
  writes?: Record<string, { status: number; body: unknown }>;
  rendered?: unknown;
  tokens?: unknown;
  text?: unknown;
  versions?: unknown;
  backups?: unknown;
  authorship?: unknown;
  upload?: unknown;
  carries?: unknown;
  cards?: unknown;
  outputs?: Record<string, string>;
}

export function renderedAnswer(stale = false) {
  const file = (format: string, exists: boolean) =>
    exists
      ? { format, path: `content/rendered/dt-overview/survey.${format}`, size: 2048, modified: "2026-12-11T10:42:00Z", stale }
      : { format, path: null, size: null, modified: null, stale: false };
  const files = [file("pdf", true), file("md", true), file("tex", false), file("docx", false)];
  return { draft: DRAFT, folder: "content/rendered/dt-overview", draft_modified: "2026-12-11T10:45:00Z", files, stale, evidence: { files: ["pdf", "md", "tex", "docx"].map((format) => file(format, false)), papers: 5, quotes: 5, genre_emits: true, problem: null, said: null } };
}

const SOURCE = { available: true, stale: false, refreshed: null, refresh_error: null };
const AIDS = ["provenance", "verbatim", "coverage", "synthesis", "figure", "uncited", "quotation", "support"];
export const FILED = {
  ...ENVELOPE,
  notice: "n",
  aid: "agenda",
  verb: "review agenda",
  draft: DRAFT,
  view: "report",
  sources: {
    aids: Object.fromEntries(AIDS.map((aid) => [aid, SOURCE])),
    style: { available: true, partial: false, silenced: 0 },
    drift: { available: true, corpus_available: true },
    accepted: { available: false, count: 0 },
  },
  pass_bound: 3,
  objective_class_count: 0,
  items: [],
  stale_spans: [],
  accepted: [],
  written: { md: "/p/content/review/dt-overview/survey.agenda.md", json: "/p/content/review/dt-overview/survey.agenda.json" },
  accepted_now: [],
  unaccepted_now: [],
};

export const CONFIRMED = { title: "Take a snapshot?", text: "This keeps it.", details: [], choices: null, expect: "e".repeat(64), snapshot: false, action: null, blocked: false };
export const SNAPPED = { payload: { ...ENVELOPE, verb: "draft dossier snapshot", draft: DRAFT, snapshot: "005-before", number: 5, label: "before", taken: true, said: "Snapshot 005-before" }, snapshot: null, gate: null };
export const ROLLED = {
  payload: { ...ENVELOPE, verb: "draft dossier rollback", draft: DRAFT, snapshot: "005-sent-to-supervisor", performed: true, restore: [DRAFT], left: [], saved_as: "007-before-rollback" },
  snapshot: null,
  gate: { ...GATE, verb: "draft gate" },
};

export const EXPORTED = { ...ENVELOPE, verb: "draft dossier export", archive: "../p/drafts-made.tar.gz", count: 6, size: 2048, tokens_lines: 0 };
export const RESTORED = {
  payload: { ...ENVELOPE, verb: "draft dossier restore", archive: "drafts-made.tar.gz", content_dir: "content", performed: true, saved: null, new: [], overwrite: [DRAFT], joined: [], tokens_add: 0, tokens_present: 0 },
  snapshot: "webapp-32-20261226-113000-a1b2",
  gate: { ...GATE, verb: "draft gate" },
};

export const SKELETONED = {
  payload: { ...ENVELOPE, verb: "draft dossier skeleton", draft: DRAFT, outline: "content/dossiers/dt-overview/survey/outline.md", title: "Twins", sections: [] },
  snapshot: null,
  gate: null,
};

const WRITTEN: Record<string, unknown> = {
  "/api/confirm": CONFIRMED,
  "/api/draft/dossier/snapshot": SNAPPED,
  "/api/draft/dossier/rollback/force": ROLLED,
  "/api/draft/dossier/export": EXPORTED,
  "/api/draft/dossier/restore/force": RESTORED,
  "/api/draft/dossier/skeleton": SKELETONED,
  "/api/draft/dossier/stamp": { payload: { ...ENVELOPE, verb: "draft dossier stamp", draft: DRAFT, digest: "d".repeat(64), stage: "draft", results_left: [], said: "Stamped. The agent's next revision starts from this text." }, snapshot: null, gate: null },
  "/api/draft/dossier/declare-author": {
    payload: { ...ENVELOPE, verb: "draft dossier declare-author", draft: DRAFT, author: "agents", snapshot: null, units: 3, steps: 1 },
    snapshot: null,
    gate: null,
  },
  "/api/review/agenda/accept": { payload: FILED, snapshot: null, gate: null },
  "/api/draft/references": { payload: { ...ENVELOPE, verb: "draft references", path: DRAFT, citekeys: ["sample_dt_overview_2024", KEY], said: "Wrote the section References. It lists the 2 papers the draft cites." }, snapshot: "webapp-37-x", gate: { ...GATE, verb: "draft gate" } },
  "/api/draft/dossier/set-language": { payload: { ...ENVELOPE, verb: "draft dossier set-language", language: "en-US", scope: "content/dossiers/dt-overview/survey/scope.md" }, snapshot: null, gate: null },
  "/api/draft/dossier/set-card": { payload: { ...ENVELOPE, verb: "draft dossier set-card", card: "mine", scope: "content/dossiers/dt-overview/survey/scope.md" }, snapshot: null, gate: null },
  "/api/review/agenda": FILED,
  "/api/review/agenda/baseline": FILED,
  "/api/draft/render": RENDERED,
  "/api/draft/evidence": EVIDENCE,
  "/api/draft/diff": DIFFED,
  "/api/draft/diff/redline": REDLINED,
  "/api/draft/retrieve/search/log": { payload: { ...searchAnswer("twin"), logged: "content/dossiers/dt-overview/survey/searches.md" }, snapshot: null, gate: null },
};

function pick(value: unknown, fallback: unknown) {
  if (value === "never") return new Promise(() => undefined);
  if (value === "offline") return Promise.reject(new TypeError("network"));
  if (typeof value === "number") return answer({ detail: "boom" }, value);
  return answer(value ?? fallback);
}

const PLANNED: readonly [string, keyof StepsPlan][] = [
  ["/api/draft/tokens/show", "tokens"],
  ["/api/draft/dossier/versions", "versions"],
  ["/api/draft/dossier/backups?", "backups"],
  ["/api/draft/dossier/backups/upload?", "upload"],
  ["/api/review/authorship", "authorship"],
  ["/api/profile/card/list", "cards"],
];

export function stepsServer(plan: StepsPlan = {}) {
  const fetcher = vi.fn((path: string) => {
    if (path.startsWith("/api/corpus/")) return answer(ledgerAnswer(path));
    if (path.startsWith("/api/draft/dossier/list")) return answer(dossierList(["dt-overview/survey", "dt-overview/other"]));
    if (path.startsWith("/api/paper")) return served(path);
    if (path.includes("steps=true")) return pick(plan.steps, stepsAnswer());
    if (path.startsWith("/api/draft/dossier/status")) return answer({ ...stepsAnswer(), dossiers: [] });
    if (path.startsWith("/api/draft/dossier/pick-targets")) return answer({ targets: { draft: DRAFT, dossier: true, outline: "o", outline_exists: false, draft_exists: true, sections: [{ number: 1, heading: "One", picks: 0, in_outline: false, in_draft: true }] }, expect: "e".repeat(64), undossiered: [] });
    if (path.startsWith("/api/draft/dossier/outline")) return pick(plan.outline, OUTLINE);
    if (path.startsWith("/api/draft/gate")) return pick(plan.gate, GATE);
    if (path === "/api/agent/scope") return answer(plan.scope?.body ?? { scope: "draft" }, plan.scope?.status ?? 200);
    if (path.startsWith("/api/draft/text?")) return pick(plan.text, { draft: DRAFT, text: "# Twins\n", expect: "e".repeat(64) });
    if (path.startsWith("/api/draft/dossier/file?")) return answer({ draft: DRAFT, name: "scope.md", text: "# Scope\n", expect: "e".repeat(64), editable: true });
    const output = path.startsWith("/api/output?") ? plan.outputs?.[new URLSearchParams(path.split("?")[1]).get("path")!] : undefined;
    if (output !== undefined) return Promise.resolve(new Response(output, { status: 200 }));
    if (path.startsWith("/api/output?")) return Promise.resolve(new Response("# Agenda\n", { status: 200 }));
    if (path === "/api/draft/text") return answer({ draft: DRAFT, expect: "f".repeat(64), snapshot: null, gate: { ...GATE, verb: "draft gate" }, agent_bound: false });
    if (path.startsWith("/api/draft/rendered?")) return pick(plan.rendered, renderedAnswer());
    const planned = PLANNED.find(([start, key]) => path.startsWith(start) && plan[key] !== undefined);
    if (planned) return pick(plan[planned[1]], null);
    if (path.startsWith("/api/draft/carry/list")) return pick(plan.carries, { draft: DRAFT, carries: [] });
    if (path.startsWith("/api/draft/style")) return answer({ ...ENVELOPE, verb: "draft style", notice: "n", view: "live", warnings: [], drafts: [] });
    if (path in WRITTEN) {
      const refused = plan.writes?.[path];
      return refused ? answer(refused.body, refused.status) : answer(WRITTEN[path]);
    }
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
