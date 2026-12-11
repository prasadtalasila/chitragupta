import type { LocationQuery, LocationQueryRaw } from "vue-router";

import type { Run } from "@/workspace/catalogue";

export type CorpusGroup = "papers" | "topics" | "cost" | "maintain" | "health";

export type TopicsView = "table" | "graph" | "path" | "disagreements";

export type CorpusKind = "papers" | "topics" | "job" | "runs" | "usage" | "tokens";

export interface CorpusView {
  id: string;
  group: CorpusGroup;
  label: string;
  path: string;
  kind: CorpusKind;
  // The read and write views this view is the webapp's home for.
  runs: readonly Run[];
  topics?: TopicsView;
}

export const CORPUS_GROUPS: readonly { id: CorpusGroup; label: string }[] = [
  { id: "papers", label: "Papers" },
  { id: "topics", label: "Topics" },
  { id: "cost", label: "Cost" },
  { id: "maintain", label: "Maintain" },
  { id: "health", label: "Health" },
];

function topics(view: TopicsView, label: string, runs: readonly Run[] = []): CorpusView {
  return { id: `topics-${view}`, group: "topics", label, path: `/corpus/topics/${view}`, kind: "topics", runs, topics: view };
}

export const CORPUS_VIEWS: readonly CorpusView[] = [
  { id: "ledger", group: "papers", label: "Ledger", path: "/corpus/ledger", kind: "papers", runs: ["GET /api/corpus/ledger"] },
  { id: "search", group: "papers", label: "Search", path: "/corpus/search", kind: "papers", runs: [] },
  { id: "usage", group: "papers", label: "Usage", path: "/corpus/usage", kind: "usage", runs: ["GET /api/draft/dossier/discover"] },
  topics("table", "Table", ["GET /api/corpus/topics"]),
  topics("graph", "Graph"),
  topics("path", "Path"),
  topics("disagreements", "Disagreements"),
  { id: "tokens", group: "cost", label: "Tokens", path: "/corpus/tokens", kind: "tokens", runs: ["GET /api/draft/tokens/show"] },
  { id: "sync", group: "maintain", label: "Sync", path: "/corpus/sync", kind: "job", runs: [] },
  { id: "enrich", group: "maintain", label: "Enrich", path: "/corpus/enrich", kind: "job", runs: [] },
  { id: "discover", group: "maintain", label: "Discover", path: "/corpus/discover", kind: "runs", runs: ["GET /api/corpus/discover", "POST /api/corpus/discover/out"] },
  { id: "doctor", group: "health", label: "Doctor", path: "/corpus/doctor", kind: "runs", runs: ["GET /api/doctor"] },
];

export function corpusView(id: unknown): CorpusView {
  return CORPUS_VIEWS.find((view) => view.id === id) ?? CORPUS_VIEWS[1]!;
}

const PAPER_KEYS = ["q", "in", "author", "status", "collection", "sort", "desc", "sel"];
const TOPIC_KEYS = ["pin", "sel", "paper", "origins", "edges", "groups", "inflation", "ask", "q", "hops", "open"];

// Moving between views keeps the query the next view reads: the papers' filters, or the topics' settings.
export function keptQuery(from: CorpusView, to: CorpusView, query: LocationQuery): LocationQueryRaw {
  if (from.kind !== to.kind || (to.kind !== "papers" && to.kind !== "topics")) return {};
  const keys = to.kind === "papers" ? PAPER_KEYS.filter((key) => to.id === "search" || (key !== "q" && key !== "in")) : TOPIC_KEYS.filter((key) => key !== "ask");
  return Object.fromEntries(keys.filter((key) => query[key] !== undefined).map((key) => [key, query[key]]));
}
