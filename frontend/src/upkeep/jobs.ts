import type { Run } from "@/workspace/catalogue";

export interface Job {
  id: string;
  label: string;
  does: string;
  // Its write: the route, the button's words and the confirmation's, and the dossier files under an editor that it
  // changes, "" being the draft itself. `after`: offered once the job has listed what it found.
  write?: { route: string; label: string; action: string; edits: readonly string[]; after?: boolean };
}

export const JOBS: readonly Job[] = [
  { id: "corpus", label: "Corpus changes", does: "Finds papers the draft relies on that are no longer in the corpus, and new papers its own searches would find." },
  {
    id: "renames",
    label: "Renamed citekeys",
    does: "Swaps citekeys that a sync recorded as renamed, in the draft and its dossier.",
    write: { route: "/api/draft/dossier/apply-renames", label: "Apply…", action: "Apply the renames", edits: ["", "sections.md"] },
  },
  {
    id: "unused",
    label: "Unused evidence",
    does: "Removes notes in evidence.md on papers the draft does not cite.",
    write: { route: "/api/draft/dossier/prune/apply", label: "Prune…", action: "Prune the evidence", edits: [] },
  },
  { id: "wording", label: "Evidence wording", does: "Warns when a claim in evidence.md is its own quote with the words moved." },
  {
    id: "acronyms",
    label: "Acronyms",
    does: "Suggests acronyms the draft or its glossary defines and your vocabulary lacks.",
    write: { route: "/api/draft/dossier/acronyms-suggest/apply", label: "Add them…", action: "Add the acronyms", edits: [], after: true },
  },
];

// The options the jobs' own buttons do not give.
export const FORMS: readonly Run[] = ["GET /api/draft/dossier/status", "GET /api/draft/dossier/check-evidence", "GET /api/draft/dossier/acronyms-suggest", "POST /api/draft/dossier/prune/apply"];
export const FORM_LABELS = {
  "GET /api/draft/dossier/status": "Full status…",
  "GET /api/draft/dossier/check-evidence": "Evidence wording, with scores…",
  "GET /api/draft/dossier/acronyms-suggest": "Suggested acronyms",
  "POST /api/draft/dossier/prune/apply": "Prune chosen citekeys…",
} as const;
