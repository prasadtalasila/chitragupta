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
const profiles = guide("profiles");

export const SCREEN_HELP: Readonly<Record<Exclude<Screen, "corpus" | "draft">, HelpPlace>> = {
  landing: ui("-home"),
  reader: outline("-picking-from-the-reader"),
  book: book("-the-steps-at-a-glance"),
  dossier: iterating("-step-2-leave-the-dossier-alone"),
  profiles: profiles("-step-1-make-a-card"),
  activity: review("-activity-every-draft-at-once"),
};

const CORPUS = ui("-corpus");
const TOPICS = explore("-the-graph-around-the-topics-you-choose");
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
const AIDS = review("-the-checks-page");
const VERSIONS = backup("-the-versions-page");
const UPKEEP = iterating("-working-notes-and-upkeep");

export const STEP_HELP: Readonly<Record<string, HelpPlace>> = {
  scope: SCOPE,
  outline: outline("-step-1-declare-your-own-structure"),
  skeleton: writing("-if-you-asked-for-a-skeleton-first"),
  content: iterating("-read-edit-and-side-by-side"),
  render: OUTPUT,
  carries: iterating("-carrying-a-section-to-another-draft"),
  figures: figures("-figures-the-figures-step"),
  checks: AIDS,
  style: review("-style-the-prose-and-the-papers-to-write-like"),
  report: review("-the-agenda-as-one-worklist"),
  tokens: STEPS,
  versions: VERSIONS,
  "working-notes": UPKEEP,
  upkeep: UPKEEP,
};

const RETRIEVAL = outline("-step-3-search-the-corpus-for-a-section");

// The guide section for what the address shows, which the Help sheet opens first.
export function helpFor({ meta, query: asked }: Pick<RouteLocationNormalizedLoaded, "meta" | "query">): HelpPlace {
  const screen = screenOf(meta);
  if (screen === "corpus") return CORPUS_HELP[corpusView(meta.view).id]!;
  if (screen === "draft") {
    const step = stepOf(String(asked.step))?.id ?? "content";
    return step === "outline" && asked.retrieval === "open" ? RETRIEVAL : STEP_HELP[step]!;
  }
  return SCREEN_HELP[screen];
}
