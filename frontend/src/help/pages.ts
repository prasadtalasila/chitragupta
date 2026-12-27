import type { RouteLocationNormalizedLoaded } from "vue-router";

import { corpusView } from "@/corpus/views";
import { type Screen, screenOf } from "@/shell/screens";
import { stepOf } from "@/workspace/catalogue";

export interface HelpPlace {
  slug: string;
  at: string;
}

function guide(slug: string): (at: string) => HelpPlace {
  return (at) => ({ slug: `web-${slug}`, at });
}

const ui = guide("user-interface");
const explore = guide("explore");
const library = guide("import-library");
const query = guide("query");
const writing = guide("writing-a-draft");
const outline = guide("outline-and-retrieval");
const figures = guide("figures-and-tldr");
const iterating = guide("draft-iteration");
const backup = guide("backup");
const review = guide("review");
const book = guide("writing-a-book");

export const SCREEN_HELP: Readonly<Record<Exclude<Screen, "corpus" | "draft">, HelpPlace>> = {
  landing: ui("-home"),
  reader: outline("-picking-from-the-reader"),
  book: book("-the-steps-at-a-glance"),
  dossier: iterating("-step-2-leave-the-dossier-alone"),
  review: review("-the-review-page"),
  activity: review("-activity-every-draft-at-once"),
};

const CORPUS = ui("-corpus");
const TOPICS = explore("-the-grouped-opening-view");
const CITATIONS = explore("-citations-what-your-corpus-cites-and-what-cites-it");

export const CORPUS_HELP: Readonly<Record<string, HelpPlace>> = {
  search: CORPUS,
  query: query("-step-1-ask"),
  ledger: CORPUS,
  usage: explore("-where-the-drafts-used-a-paper"),
  "topics-table": TOPICS,
  "topics-graph": TOPICS,
  "topics-path": explore("-the-path-between-two-pinned-topics"),
  "topics-disagreements": explore("-where-the-two-families-disagree"),
  "citations-table": CITATIONS,
  "citations-graph": CITATIONS,
  sync: library("-syncing-what-is-in-papers"),
  discover: explore("-ask-about-topics"),
  tokens: CORPUS,
  doctor: CORPUS,
};

const STEPS = ui("-side-pane-a-drafts-steps");
const SCOPE = writing("-step-2-create-it-and-the-dossier-comes-with-it");
const OUTPUT = writing("-step-6-gate-references-render");
const AIDS = review("-the-aids-as-steps");
const REUSE = review("-provenance-and-verbatim-reuse");
const DOSSIER = iterating("-step-2-leave-the-dossier-alone");
const VERSIONS = backup("-compare-two-versions");
const ARCHIVE = backup("-backing-up-drafts-export-and-restore");
const RENAMES = iterating("-re-grounding-renamed-citekeys-and-the-copy-edit-pass");

export const STEP_HELP: Readonly<Record<string, HelpPlace>> = {
  scope: SCOPE,
  outline: outline("-step-1-declare-your-own-structure"),
  sections: RENAMES,
  retrieval: outline("-step-3-search-the-corpus-for-a-section"),
  language: STEPS,
  skeleton: writing("-if-you-asked-for-a-skeleton-first"),
  content: iterating("-read-edit-and-side-by-side"),
  references: OUTPUT,
  render: OUTPUT,
  carries: iterating("-carrying-a-section-to-another-draft"),
  "evidence-sidecar": OUTPUT,
  figures: figures("-figures-the-figures-step"),
  redline: VERSIONS,
  tldr: figures("-tldr-reading-and-writing-a-papers-summary"),
  style: iterating("style"),
  overlap: REUSE,
  report: review("-the-agenda-as-one-worklist"),
  "style-notes": AIDS,
  figure: AIDS,
  verbatim: REUSE,
  coverage: iterating("coverage"),
  provenance: REUSE,
  quotation: AIDS,
  support: AIDS,
  synthesis: AIDS,
  uncited: iterating("uncited"),
  union: AIDS,
  authorship: review("-who-wrote-what"),
  digest: AIDS,
  tokens: STEPS,
  snapshot: backup("-take-a-snapshot"),
  versions: VERSIONS,
  rollback: backup("-roll-back-to-a-version"),
  "declare-author": VERSIONS,
  restore: ARCHIVE,
  "reviewer-copy": backup("-read-the-redline"),
  "mark-revision": backup("-take-a-snapshot"),
  export: ARCHIVE,
  status: STEPS,
  brief: STEPS,
  "check-evidence": STEPS,
  acronyms: RENAMES,
  prune: STEPS,
  stage: STEPS,
  "style-sample": STEPS,
  steering: DOSSIER,
  "figure-conventions": SCOPE,
};

// The guide section for what the address shows, which the Help sheet opens first.
export function helpFor({ meta, query: asked }: Pick<RouteLocationNormalizedLoaded, "meta" | "query">): HelpPlace {
  const screen = screenOf(meta);
  if (screen === "corpus") return CORPUS_HELP[corpusView(meta.view).id]!;
  if (screen === "draft") return STEP_HELP[stepOf(String(asked.step))?.id ?? "content"]!;
  return SCREEN_HELP[screen];
}
