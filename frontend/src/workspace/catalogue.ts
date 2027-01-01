import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { FILLED_MARK, type Mark, stageMark, STALE_MARK, TASK_MARKS } from "@/steps/marks";

export type Group = "prepare" | "draft" | "review" | "cost" | "backup" | "dossier";

export type StepView = "document" | "skeleton" | "outline" | "agenda" | "render" | "figures" | "tokens" | "versions" | "carries" | "checks" | "style" | "notes" | "upkeep";

// A run is a view's method and route, as `read-views.json` and `write-views.json` name it: "GET /api/…" or "POST /api/…".
export type Run = `${"GET" | "POST"} /api/${string}`;

export interface Step {
  id: string;
  group: Group;
  label: string;
  guided: boolean;
  view: StepView;
  runs: readonly Run[];
  // A payload id, "stage" or "stage.task"; the first the payload holds marks the step.
  marks: readonly string[];
  file?: string;
  // Views homed here that the step's own view draws, not its row of buttons.
  also?: readonly Run[];
}

export const GROUPS: readonly { id: Group; label: string }[] = [
  { id: "prepare", label: "Prepare" },
  { id: "draft", label: "Draft" },
  { id: "review", label: "Review" },
  { id: "cost", label: "Cost" },
  { id: "backup", label: "Backup" },
  { id: "dossier", label: "Dossier" },
];

function step(id: string, group: Group, label: string, view: StepView, runs: readonly Run[], more: Partial<Step> = {}): Step {
  return { id, group, label, guided: false, view, runs, marks: [], ...more };
}

const GUIDED = { guided: true };

function filed(leaf: string): readonly Run[] {
  return [`GET /api/review/${leaf}`, `POST /api/review/${leaf}/write`];
}

// Every run of each check, by its aid: the one that prints its report first.
export const CHECK_RUNS: Readonly<Record<string, readonly Run[]>> = {
  provenance: ["GET /api/review/provenance", "POST /api/review/provenance", "POST /api/review/provenance/recheck", "GET /api/review/sources"],
  support: filed("support"),
  quotation: filed("quotation"),
  coverage: [...filed("coverage"), "GET /api/review/candidates"],
  verbatim: [
    ...filed("verbatim/scan"),
    "GET /api/review/verbatim/overlap",
    "GET /api/review/verbatim/locate",
    "GET /api/review/verbatim/recheck",
    "POST /api/review/verbatim/refile",
    "GET /api/review/verbatim-cards",
  ],
  uncited: [...filed("uncited"), "POST /api/review/uncited/refile", "GET /api/review/uncited-cards"],
  synthesis: filed("synthesis"),
  authorship: filed("authorship"),
  digest: ["GET /api/review/digest", "POST /api/review/digest", "POST /api/review/digest/baseline"],
  union: filed("union"),
  figure: filed("figure"),
  reader: ["GET /api/review/reader", "GET /api/review/reader/brief"],
};

// The Reader cards' own.
const READER_RUNS: readonly Run[] = ["POST /api/review/reader/knows", "POST /api/review/reader/forgets"];

// The Checks page's own: Figures has the check on figures.
const CHECKED = Object.keys(CHECK_RUNS).filter((aid) => aid !== "figure");

export const CATALOGUE: readonly Step[] = [
  step("scope", "prepare", "Scope", "document", [], { ...GUIDED, file: "scope.md", marks: ["scope"], also: ["POST /api/draft/dossier/set-language", "POST /api/draft/dossier/set-card"] }),
  step("outline", "prepare", "Outline", "outline", ["GET /api/draft/dossier/outline"], {
    ...GUIDED,
    marks: ["outline"],
    also: [
      "POST /api/draft/dossier/skeleton",
      "POST /api/draft/dossier/rename-heading/apply",
      "GET /api/draft/retrieve/search",
      "GET /api/draft/retrieve/evidence",
      "POST /api/draft/retrieve/search/log",
      "POST /api/draft/retrieve/evidence/log",
    ],
  }),
  step("skeleton", "draft", "Skeleton", "skeleton", [], {
    ...GUIDED,
    also: ["GET /api/draft/dossier/points", "POST /api/draft/dossier/points/settle", "POST /api/draft/dossier/drop-pick/apply", "POST /api/draft/dossier/init/skeleton", "POST /api/draft/dossier/stage"],
  }),
  step("content", "draft", "Content", "document", [], { ...GUIDED, marks: ["draft.write"], also: ["POST /api/draft/references"] }),
  step("render", "draft", "Render", "render", ["POST /api/draft/render"], { ...GUIDED, marks: ["output.render"], also: ["POST /api/draft/evidence"] }),
  step("figures", "draft", "Figures", "figures", [], {
    also: [
      "GET /api/figure/list",
      "GET /api/figure/check",
      "GET /api/figure/sync/check",
      "POST /api/figure/sync/write",
      "POST /api/figure/look",
      "POST /api/figure/look/draft",
      "POST /api/figure/new",
      ...CHECK_RUNS.figure!,
      "POST /api/draft/dossier/figure-conventions",
    ],
  }),
  // The carry routes are the dialog's and this view's own, as the picks are, so no generic runs view hosts them.
  step("carries", "draft", "Carries", "carries", []),
  step("checks", "review", "Checks", "checks", [], {
    ...GUIDED,
    also: ["GET /api/review/results", ...CHECKED.flatMap((aid) => CHECK_RUNS[aid]!), "POST /api/review/coverage/reject", "POST /api/review/coverage/unreject", "POST /api/draft/dossier/declare-author", ...READER_RUNS],
  }),
  step("style", "review", "Style", "style", [], {
    ...GUIDED,
    marks: ["check.prose"],
    also: [
      "GET /api/draft/style",
      "POST /api/draft/style/fix",
      "POST /api/draft/style/dismiss",
      "POST /api/draft/style/restore",
      // A spelling card's, in Edit view.
      "GET /api/draft/style/suggest",
      "POST /api/draft/style/add-word",
      "GET /api/draft/dossier/style",
      "POST /api/draft/dossier/style/from",
      "GET /api/draft/style-notes/show",
    ],
  }),
  step("report", "review", "Report", "agenda", ["GET /api/review/agenda", "POST /api/review/agenda", "POST /api/review/agenda/baseline"], {
    ...GUIDED,
    marks: ["check.agenda", "check"],
    also: ["POST /api/review/agenda/accept", "POST /api/review/agenda/unaccept"],
  }),
  step("tokens", "cost", "Tokens", "tokens", ["GET /api/draft/tokens/show"], GUIDED),
  step("versions", "backup", "Versions", "versions", ["GET /api/draft/dossier/versions"], {
    ...GUIDED,
    also: [
      "POST /api/draft/dossier/snapshot",
      "POST /api/draft/dossier/rollback/force",
      "POST /api/draft/diff",
      "POST /api/draft/diff/redline",
      "GET /api/draft/dossier/backups",
      "POST /api/draft/dossier/export",
      "POST /api/draft/dossier/restore/force",
    ],
  }),
  step("working-notes", "dossier", "Working notes", "notes", [], {
    also: ["GET /api/draft/dossier/sections", "POST /api/draft/dossier/sections/write", "GET /api/draft/dossier/brief"],
  }),
  step("upkeep", "dossier", "Upkeep", "upkeep", [], {
    also: [
      "GET /api/draft/dossier/upkeep",
      "GET /api/draft/dossier/status",
      "POST /api/draft/dossier/apply-renames",
      "POST /api/draft/dossier/prune/apply",
      "GET /api/draft/dossier/check-evidence",
      "GET /api/draft/dossier/acronyms-suggest",
      "POST /api/draft/dossier/acronyms-suggest/apply",
    ],
  }),
];

// A step that is gone, or a stage of the screen before the workspace: its link, its saved tick and its old label lead to
// the step that took it over. `opens` is what the address then asks for: the step, and anything it opens with.
export interface Merged {
  label?: string;
  opens: Readonly<{ step: string; [name: string]: string }>;
}

export const MERGED: Readonly<Record<string, Merged>> = {
  snapshot: { label: "Snapshot", opens: { step: "versions" } },
  rollback: { label: "Roll back", opens: { step: "versions" } },
  "reviewer-copy": { label: "Reviewer copy", opens: { step: "versions" } },
  restore: { label: "Restore", opens: { step: "versions" } },
  export: { label: "Export", opens: { step: "versions" } },
  redline: { label: "Redline", opens: { step: "versions" } },
  "mark-revision": { label: "Mark revision", opens: { step: "versions" } },
  overlap: { label: "Text overlap", opens: { step: "checks", check: "verbatim" } },
  verbatim: { label: "Verbatim", opens: { step: "checks", check: "verbatim" } },
  coverage: { label: "Coverage", opens: { step: "checks", check: "coverage" } },
  provenance: { label: "Provenance", opens: { step: "checks", check: "provenance" } },
  quotation: { label: "Quotation", opens: { step: "checks", check: "quotation" } },
  support: { label: "Support", opens: { step: "checks", check: "support" } },
  synthesis: { label: "Synthesis", opens: { step: "checks", check: "synthesis" } },
  uncited: { label: "Uncited", opens: { step: "checks", check: "uncited" } },
  union: { label: "Union", opens: { step: "checks", check: "union" } },
  digest: { label: "Digest", opens: { step: "checks", check: "digest" } },
  authorship: { label: "Authorship", opens: { step: "checks", check: "authorship" } },
  "declare-author": { label: "Declare author", opens: { step: "checks", check: "authorship" } },
  retrieval: { label: "Retrieval", opens: { step: "outline", retrieval: "open" } },
  references: { label: "References", opens: { step: "content" } },
  tldr: { opens: { step: "content" } },
  language: { label: "Language", opens: { step: "scope" } },
  "evidence-sidecar": { label: "Evidence sidecar", opens: { step: "render" } },
  "style-notes": { label: "Style notes", opens: { step: "style", tab: "papers" } },
  "style-sample": { label: "Style sample", opens: { step: "style", tab: "papers" } },
  figure: { label: "Figure", opens: { step: "figures" } },
  "figure-conventions": { label: "Figure conventions", opens: { step: "figures" } },
  sections: { label: "Sections", opens: { step: "working-notes" } },
  brief: { label: "Brief", opens: { step: "working-notes", tab: "evidence" } },
  steering: { label: "Steering", opens: { step: "working-notes", tab: "steering" } },
  status: { label: "Status", opens: { step: "upkeep" } },
  "check-evidence": { label: "Check evidence", opens: { step: "upkeep" } },
  acronyms: { label: "Acronyms", opens: { step: "upkeep" } },
  prune: { label: "Prune", opens: { step: "upkeep" } },
  stage: { label: "Skeleton stage", opens: { step: "skeleton" } },
  evidence: { opens: { step: "outline", retrieval: "open" } },
  draft: { opens: { step: "content" } },
  check: { opens: { step: "report" } },
  output: { opens: { step: "render" } },
};

export function mergedOf(id: string): Merged | null {
  return Object.hasOwn(MERGED, id) ? MERGED[id]! : null;
}

export type PrepMark = "done" | "filled" | "empty";

export function prepMarks(entry: StepsEntry | null): Record<"scope" | "outline" | "evidence", PrepMark> {
  const of = (id: string): PrepMark => {
    const stage = entry?.stages.find((each) => each.id === id);
    if (stage?.state === "done") return "done";
    return stage?.filled ? "filled" : "empty";
  };
  return { scope: of("scope"), outline: of("outline"), evidence: of("evidence") };
}

export const RUN_LABELS: Readonly<Partial<Record<Run, string>>> = {
  "GET /api/review/verbatim/overlap": "Text overlap…",
  "GET /api/review/verbatim/locate": "Locate…",
  "GET /api/review/reader/brief": "Print a card with the terms taught earlier…",
  "GET /api/review/agenda": "Show the agenda",
  "POST /api/review/agenda": "Rerun the agenda",
  "POST /api/review/agenda/baseline": "Recheck the agenda",
  "GET /api/corpus/topics": "Show the matches",
  "GET /api/corpus/discover": "Ask",
  "GET /api/doctor": "Check the toolchain",
};

export const GUIDED_IDS: readonly string[] = CATALOGUE.filter((found) => found.guided).map((found) => found.id);

// The step an id names, or the one that took it over.
export function stepOf(id: string): Step | null {
  const now = mergedOf(id)?.opens.step ?? id;
  return CATALOGUE.find((found) => found.id === now) ?? null;
}

type Stage = StepsEntry["stage"];

// The draft file holds points, or prose that is not finished: it is never shown as the full draft.
export function unwritten(stage: Stage | undefined): boolean {
  return stage === "skeleton-planned" || stage === "skeleton" || stage === "expanding";
}

export const STAGE_NAMES: Readonly<Record<NonNullable<Stage>, string>> = {
  "skeleton-planned": "Skeleton planned",
  skeleton: "Skeleton",
  expanding: "Expanding",
  draft: "Draft",
  revised: "Revised",
};

const NOT_WRITTEN: Mark = { icon: TASK_MARKS.pending.icon, words: "not written" };

function skeletonMark({ stage, skeleton }: StepsEntry): Mark {
  if (stage === "skeleton-planned") return NOT_WRITTEN;
  if (stage === "skeleton") return { icon: FILLED_MARK.icon, words: "ready to expand" };
  if (!skeleton) return TASK_MARKS.not_used;
  return { icon: TASK_MARKS.done.icon, words: stage === "expanding" ? "expanding" : "expanded" };
}

// The step's mark from the steps payload, or null where it maps to nothing the payload holds.
export function markOf(found: Step, entry: StepsEntry | null, staleRender = false): Mark | null {
  if (staleRender && found.id === "render") return STALE_MARK;
  if (entry && found.id === "skeleton") return skeletonMark(entry);
  if (entry && found.id === "content" && unwritten(entry.stage)) return NOT_WRITTEN;
  for (const id of found.marks) {
    const [stageId, taskId] = id.split(".");
    const stage = entry?.stages.find((each) => each.id === stageId);
    if (!stage) continue;
    if (!taskId) return stageMark(stage);
    const task = stage.tasks.find((each) => each.id === taskId);
    if (task) return TASK_MARKS[task.state];
  }
  return null;
}
