import type cytoscape from "cytoscape";
import type { Core } from "cytoscape";
import { vi } from "vitest";

import type { TopicGraph } from "@/api/generated/api/topic-graph";
import type { DiscoverAround, DiscoverPayload } from "@/api/generated/corpus/discover";
import * as topicsApi from "@/api/topics";
import type { Ask, DraftUse } from "@/api/topics";
import { Refusal } from "@/api/client";

import data from "./topics-data.json";

export const GRAPH = data.graph as unknown as TopicGraph;
export const EMERGENT = data.emergent as unknown as TopicGraph;
export const DATA = data as unknown as {
  groups: Record<string, DiscoverPayload>;
  topic: Record<string, DiscoverPayload>;
  hops: Record<string, DiscoverPayload>;
  hopsSemantic: DiscoverPayload;
  why: DiscoverPayload;
  clusters: DiscoverPayload;
  clusters15: DiscoverPayload;
  pathSemantic: DiscoverPayload;
  pathOverlap: DiscoverPayload;
  compare: DiscoverPayload;
  paper: DiscoverPayload;
};

export const TWIN = "digital twin";
export const ANOMALY = "anomaly detection";
export const STANDARDS = "interoperability standards";
export const FACTORY = "sample_dt_factory_2022";
export const ANOMALY_PAPER = "sample_ml_anomaly_2023";

function one(value: Ask[string]): string | undefined {
  return typeof value === "string" ? value : undefined;
}

// The core's walk over the sample's links: within the steps, nearest first, then by papers shared, then by label.
export function aroundOf(ask: Ask, graph: TopicGraph = filtered(one(ask.origins), one(ask.min_papers))): DiscoverAround {
  const list = (value: Ask[string]) => (typeof value === "string" ? [value] : [...(value ?? [])]);
  const [names, whole] = [list(ask.around), new Map(GRAPH.topics.map((topic) => [topic.label, topic]))];
  const [chosen, missing] = [names.filter((name) => whole.has(name)), names.filter((name) => !whole.has(name))];
  const kept = new Set([...graph.topics.map((topic) => topic.label), ...chosen]);
  const edges = [...(ask.family === "semantic" ? [] : GRAPH.edges_overlap), ...(ask.family === "overlap" ? [] : GRAPH.edges_semantic)];
  const steps = new Map(chosen.map((label) => [label, 0]));
  const most = ask.steps === "all" ? Infinity : Number(ask.steps);
  for (let step = 1; step <= most; step += 1) {
    const next = edges.flatMap(({ a, b }) => [[a, b], [b, a]] as const).filter(([from, to]) => steps.get(from) === step - 1 && !steps.has(to) && kept.has(to));
    if (!next.length) break;
    for (const [, to] of next) steps.set(to, step);
  }
  const near = [...steps].map(([label, step]) => ({ label, step, shared: 0 }));
  const topics = [...near.filter((topic) => !topic.step), ...near.filter((topic) => topic.step).sort((a, b) => a.step - b.step || (a.label < b.label ? -1 : 1))];
  const envelope = { verb: "corpus discover" as const, command: `python -m chitragupta.corpus discover --around ${names.join(" ")}`, version: "9", notes: [] };
  return {
    ...envelope,
    view: "around",
    chosen,
    missing,
    steps: ask.steps === "all" ? "all" : Number(ask.steps),
    families: ask.family === undefined ? ["overlap", "semantic"] : list(ask.family),
    topics: topics.slice(0, ask.limit === undefined ? undefined : Math.max(Number(ask.limit), chosen.length)),
    total: topics.length,
    corpus: kept.size,
  };
}

// Answers as the route would for the sample project; anything it does not hold is refused.
export function answerFor(ask: Ask): DiscoverPayload {
  if (ask.around) return aroundOf(ask);
  if (ask.groups) return DATA.groups[String(Math.min(5, Number(ask.groups)))]!;
  if (ask.clusters) return ask.inflation === "1.5" ? DATA.clusters15 : DATA.clusters;
  if (ask.why) return DATA.why;
  if (ask.path) return ask.family === "overlap" ? DATA.pathOverlap : DATA.pathSemantic;
  if (ask.compare) return DATA.compare;
  if (ask.paper) return DATA.paper;
  const phrase = one(ask.phrase)!;
  if (ask.hops) return ask.family === "semantic" ? DATA.hopsSemantic : DATA.hops[phrase]!;
  return DATA.topic[phrase]!;
}

// The sample's real graph, or for a Nodes choice its topics of those classes and the edges between them.
export function filtered(origins?: string, minPapers = "1"): TopicGraph {
  if (origins === undefined && minPapers === "1") return GRAPH;
  if (origins === "emergent" && minPapers === "1") return EMERGENT;
  const kept = new Set(GRAPH.topics.filter((topic) => (origins ?? topic.origin).split(",").includes(topic.origin) && topic.members.length >= Number(minPapers)).map((topic) => topic.label));
  const both = (edge: { a: string; b: string }) => kept.has(edge.a) && kept.has(edge.b);
  return { ...GRAPH, topics: GRAPH.topics.filter((topic) => kept.has(topic.label)), edges_overlap: GRAPH.edges_overlap.filter(both), edges_semantic: GRAPH.edges_semantic.filter(both) };
}

export const USE: DraftUse[] = [
  { topic: "topic-0", members: 2, used: 1, rejected: 1, unused: 0 },
  { topic: TWIN, members: 5, used: 3, rejected: 1, unused: 1 },
  { topic: ANOMALY, members: 1, used: 0, rejected: 0, unused: 1 },
  { topic: STANDARDS, members: 4, used: 2, rejected: 0, unused: 2 },
];

export function topicsServer(graph: (origins?: string, minPapers?: string) => Promise<TopicGraph> = (origins, minPapers) => Promise.resolve(filtered(origins, minPapers)), use: DraftUse[] | null = null) {
  const asks: Ask[] = [];
  const used = vi.spyOn(topicsApi, "getDraftUse").mockImplementation(() => (use === null ? Promise.reject(new Refusal("409", "topics are not built")) : Promise.resolve(use)));
  const loaded = vi.spyOn(topicsApi, "getTopicGraph").mockImplementation(graph);
  const asked = vi.spyOn(topicsApi, "discover").mockImplementation((ask) => {
    asks.push(ask);
    return Promise.resolve(answerFor(ask));
  });
  return { asks, loaded, asked, used };
}

export const pane = { width: 900, height: 700 };
export const made: Core[] = [];

// The real cytoscape without a renderer. The one that only lays circles out has no container, and is not kept.
export async function headless(original: () => Promise<unknown>) {
  const { default: real } = (await original()) as { default: typeof cytoscape };
  const make = (options: cytoscape.CytoscapeOptions) => {
    const cy = real({ ...options, container: undefined, headless: true, styleEnabled: true });
    if (!options.container) return cy;
    cy.width = (() => pane.width) as never;
    cy.height = (() => pane.height) as never;
    made.push(cy);
    return cy;
  };
  return { default: Object.assign(make, { use: real.use }) };
}

export const last = () => made.at(-1)!;
export const element = (id: string) => last().getElementById(id);
export const ids = () => last().elements().map((each) => each.id());
export const nodeIds = () => last().nodes().map((each) => each.id()).sort();
export const placesOf = () => Object.fromEntries(last().nodes().map((node) => [node.id(), { ...node.position() }]));
