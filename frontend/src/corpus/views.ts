import type { LocationQuery, LocationQueryRaw } from "vue-router";

import type { Run } from "@/workspace/catalogue";

export type CorpusGroup = "papers" | "topics" | "citations" | "maintain" | "project";

export type TopicsView = "table" | "graph" | "path" | "disagreements";

export type CitationsView = "table" | "graph";

export type CorpusKind = "papers" | "topics" | "citations" | "job" | "runs" | "usage" | "tokens" | "query";

export interface CorpusView {
  id: string;
  group: CorpusGroup;
  label: string;
  path: string;
  kind: CorpusKind;
  // The read and write views this view is the webapp's home for.
  runs: readonly Run[];
  topics?: TopicsView;
  citations?: CitationsView;
}

export const CORPUS_GROUPS: readonly { id: CorpusGroup; label: string }[] = [
  { id: "papers", label: "Papers" },
  { id: "topics", label: "Topics" },
  { id: "citations", label: "Citations" },
  { id: "maintain", label: "Maintain" },
  { id: "project", label: "Project" },
];

function topics(view: TopicsView, label: string, runs: readonly Run[] = []): CorpusView {
  return { id: `topics-${view}`, group: "topics", label, path: `/corpus/topics/${view}`, kind: "topics", runs, topics: view };
}

export const CORPUS_VIEWS: readonly CorpusView[] = [
  { id: "search", group: "papers", label: "Find", path: "/corpus/search", kind: "papers", runs: [] },
  { id: "query", group: "papers", label: "Query", path: "/corpus/query", kind: "query", runs: [] },
  { id: "ledger", group: "papers", label: "Ledger", path: "/corpus/ledger", kind: "papers", runs: ["GET /api/corpus/ledger"] },
  { id: "usage", group: "papers", label: "Usage", path: "/corpus/usage", kind: "usage", runs: ["GET /api/draft/dossier/discover"] },
  topics("table", "Table", ["GET /api/corpus/topics"]),
  topics("graph", "Graph"),
  topics("path", "Path"),
  topics("disagreements", "Disagreements"),
  { id: "citations-table", group: "citations", label: "Table", path: "/corpus/citations/table", kind: "citations", runs: ["GET /api/corpus/citations"], citations: "table" },
  { id: "citations-graph", group: "citations", label: "Graph", path: "/corpus/citations/graph", kind: "citations", runs: [], citations: "graph" },
  { id: "sync", group: "maintain", label: "Sync", path: "/corpus/sync", kind: "job", runs: [] },
  { id: "enrich", group: "maintain", label: "Enrich", path: "/corpus/enrich", kind: "job", runs: [] },
  { id: "discover", group: "maintain", label: "Discover", path: "/corpus/discover", kind: "runs", runs: ["GET /api/corpus/discover", "POST /api/corpus/discover/out"] },
  { id: "tokens", group: "project", label: "Tokens", path: "/corpus/tokens", kind: "tokens", runs: ["GET /api/draft/tokens/show"] },
  { id: "doctor", group: "project", label: "Doctor", path: "/corpus/doctor", kind: "runs", runs: ["GET /api/doctor"] },
];

export function corpusView(id: unknown): CorpusView {
  return CORPUS_VIEWS.find((view) => view.id === id) ?? CORPUS_VIEWS[0]!;
}

const PAPER_KEYS = ["q", "in", "author", "status", "collection", "sort", "desc", "sel"];
const TOPIC_KEYS = ["pin", "sel", "paper", "origins", "edges", "groups", "inflation", "ask", "q", "hops", "open"];

const QUERY_KEYS = ["q", "mode", "tab", "saved"];

const CITATION_KEYS = ["filter", "find", "sort", "desc", "sel"];

function keysOf(view: CorpusView): readonly string[] {
  if (view.kind === "papers") return view.id === "search" ? PAPER_KEYS : PAPER_KEYS.filter((key) => key !== "q" && key !== "in");
  if (view.kind === "topics") return TOPIC_KEYS.filter((key) => key !== "ask");
  if (view.kind === "query") return QUERY_KEYS;
  return view.kind === "citations" ? CITATION_KEYS : [];
}

// Moving between views keeps the query the next view reads: the papers' filters, or the topics' or citations' settings.
export function keptQuery(from: CorpusView, to: CorpusView, query: LocationQuery): LocationQueryRaw {
  if (from.kind !== to.kind) return {};
  return Object.fromEntries(keysOf(to).filter((key) => query[key] !== undefined).map((key) => [key, query[key]]));
}
