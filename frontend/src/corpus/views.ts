import type { LocationQuery, LocationQueryRaw } from "vue-router";

import type { Run } from "@/workspace/catalogue";

export type CorpusGroup = "papers" | "topics" | "citations" | "maintain" | "project";

export type TopicsView = "table" | "graph" | "path" | "disagreements";

export type CitationsView = "table" | "graph";

export type CorpusKind = "papers" | "topics" | "citations" | "job" | "runs" | "usage" | "tokens" | "query" | "questions";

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

export const SYNC_PATH = "/corpus/sync";

export const CORPUS_VIEWS: readonly CorpusView[] = [
  { id: "search", group: "papers", label: "Find", path: "/corpus/search", kind: "papers", runs: [] },
  { id: "query", group: "papers", label: "Query", path: "/corpus/query", kind: "query", runs: [] },
  { id: "ledger", group: "papers", label: "All papers", path: "/corpus/ledger", kind: "papers", runs: ["GET /api/corpus/ledger"] },
  { id: "usage", group: "papers", label: "Usage", path: "/corpus/usage", kind: "usage", runs: ["GET /api/draft/dossier/discover"] },
  topics("table", "Table", ["GET /api/corpus/topics"]),
  topics("graph", "Graph"),
  topics("path", "Path"),
  topics("disagreements", "Disagreements"),
  { id: "discover", group: "topics", label: "Ask about topics", path: "/corpus/discover", kind: "questions", runs: ["GET /api/corpus/discover", "POST /api/corpus/discover/out"] },
  { id: "citations-table", group: "citations", label: "Table", path: "/corpus/citations/table", kind: "citations", runs: ["GET /api/corpus/citations"], citations: "table" },
  { id: "citations-graph", group: "citations", label: "Graph", path: "/corpus/citations/graph", kind: "citations", runs: [], citations: "graph" },
  { id: "sync", group: "maintain", label: "Sync and enrich", path: SYNC_PATH, kind: "job", runs: [] },
  { id: "tokens", group: "project", label: "Tokens", path: "/corpus/tokens", kind: "tokens", runs: ["GET /api/draft/tokens/show"] },
  { id: "doctor", group: "project", label: "Doctor", path: "/corpus/doctor", kind: "runs", runs: ["GET /api/doctor"] },
];

export interface MenuEntry {
  id: string;
  group: CorpusGroup;
  label: string;
  hint?: string;
  views: readonly string[];
}

export const MENU: readonly MenuEntry[] = [
  { id: "search", group: "papers", label: "Find", hint: "By citekey, author or title", views: ["search"] },
  { id: "query", group: "papers", label: "Query", hint: "Passages about a subject", views: ["query"] },
  { id: "ledger", group: "papers", label: "All papers", hint: "Every paper and its state", views: ["ledger"] },
  { id: "usage", group: "papers", label: "Usage", hint: "Which drafts cite a paper", views: ["usage"] },
  { id: "topics", group: "topics", label: "Topics", hint: "Table, graph and paths", views: ["topics-table", "topics-graph", "topics-path"] },
  { id: "disagreements", group: "topics", label: "Disagreements", hint: "Close in words, not in papers", views: ["topics-disagreements"] },
  { id: "discover", group: "topics", label: "Ask about topics", hint: "Questions, answered on the page", views: ["discover"] },
  { id: "citations", group: "citations", label: "Citations", hint: "Table and graph", views: ["citations-table", "citations-graph"] },
  { id: "sync", group: "maintain", label: "Sync and enrich", views: ["sync"] },
  { id: "tokens", group: "project", label: "Tokens", views: ["tokens"] },
  { id: "doctor", group: "project", label: "Doctor", views: ["doctor"] },
];

export function entryOf(view: CorpusView): MenuEntry {
  return MENU.find((entry) => entry.views.includes(view.id))!;
}

export function viewsOf(entry: MenuEntry): readonly CorpusView[] {
  return entry.views.map(corpusView);
}

export function corpusView(id: unknown): CorpusView {
  return CORPUS_VIEWS.find((view) => view.id === id) ?? CORPUS_VIEWS[0]!;
}

const PAPER_KEYS = ["q", "in", "author", "status", "collection", "sort", "desc", "sel"];
const TOPIC_KEYS = ["pin", "sel", "link", "origins", "edges", "groups", "inflation", "ask", "q", "hops", "papers", "many", "names", "grouped", "opened"];

const QUERY_KEYS = ["q", "mode", "tab", "saved"];

const ASK_KEYS = ["ask", "about", "paper", "a", "b", "hops", "by", "k", "origins", "papers"];

const CITATION_KEYS = ["filter", "find", "sort", "desc", "sel", "around", "dir", "cited", "cites", "many", "names", "fit"];

function keysOf(view: CorpusView): readonly string[] {
  if (view.kind === "papers") return view.id === "search" ? PAPER_KEYS : PAPER_KEYS.filter((key) => key !== "q" && key !== "in");
  if (view.kind === "topics") return TOPIC_KEYS.filter((key) => key !== "ask");
  if (view.kind === "query") return QUERY_KEYS;
  if (view.kind === "questions") return ASK_KEYS;
  return view.kind === "citations" ? CITATION_KEYS : [];
}

// The pages the Topics and Papers filters hold for.
const FILTERED: readonly CorpusKind[] = ["topics", "questions"];

// Moving between views keeps the query the next view reads: the papers' filters, or the topics' or citations' settings.
export function keptQuery(from: CorpusView, to: CorpusView, query: LocationQuery): LocationQueryRaw {
  const kept = from.kind === to.kind ? keysOf(to) : FILTERED.includes(from.kind) && FILTERED.includes(to.kind) ? ["origins", "papers"] : [];
  return Object.fromEntries(kept.filter((key) => query[key] !== undefined).map((key) => [key, query[key]]));
}
