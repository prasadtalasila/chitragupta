import { vi } from "vitest";

import type { TopicGraph } from "@/api/generated/api/topic-graph";
import type { DiscoverPayload } from "@/api/generated/corpus/discover";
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

// Answers as the route would for the sample project; anything it does not hold is refused.
export function answerFor(ask: Ask): DiscoverPayload {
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
export function filtered(origins?: string): TopicGraph {
  if (origins === undefined) return GRAPH;
  if (origins === "emergent") return EMERGENT;
  const kept = new Set(GRAPH.topics.filter((topic) => origins.split(",").includes(topic.origin)).map((topic) => topic.label));
  const both = (edge: { a: string; b: string }) => kept.has(edge.a) && kept.has(edge.b);
  return { ...GRAPH, topics: GRAPH.topics.filter((topic) => kept.has(topic.label)), edges_overlap: GRAPH.edges_overlap.filter(both), edges_semantic: GRAPH.edges_semantic.filter(both) };
}

export const USE: DraftUse[] = [
  { topic: "topic-0", members: 2, used: 1, rejected: 1, unused: 0 },
  { topic: TWIN, members: 5, used: 3, rejected: 1, unused: 1 },
  { topic: ANOMALY, members: 1, used: 0, rejected: 0, unused: 1 },
  { topic: STANDARDS, members: 4, used: 2, rejected: 0, unused: 2 },
];

export function topicsServer(graph: (origins?: string) => Promise<TopicGraph> = (origins) => Promise.resolve(filtered(origins)), use: DraftUse[] | null = null) {
  const asks: Ask[] = [];
  const used = vi.spyOn(topicsApi, "getDraftUse").mockImplementation(() => (use === null ? Promise.reject(new Refusal("409", "topics are not built")) : Promise.resolve(use)));
  const loaded = vi.spyOn(topicsApi, "getTopicGraph").mockImplementation(graph);
  const asked = vi.spyOn(topicsApi, "discover").mockImplementation((ask) => {
    asks.push(ask);
    return Promise.resolve(answerFor(ask));
  });
  return { asks, loaded, asked, used };
}

export interface FakeTarget {
  data(key: string): unknown;
}

type Handler = (event: { target: unknown }) => void;

export class FakeCy {
  static made: FakeCy[] = [];
  added: { data: Record<string, unknown>; classes?: string }[] = [];
  handlers: { event: string; selector: string | null; fn: Handler }[] = [];
  layouts: string[] = [];
  styles: unknown[] = [];
  fitted = 0;
  destroyed = false;
  private at = { zoom: 1, pan: { x: 0, y: 0 } };

  constructor(readonly options: { style: unknown }) {
    this.styles.push(options.style);
    FakeCy.made.push(this);
  }

  on(event: string, selector: string | Handler, fn?: Handler): void {
    this.handlers.push(typeof selector === "string" ? { event, selector, fn: fn! } : { event, selector: null, fn: selector });
  }

  elements() {
    return { remove: () => (this.added = []) };
  }

  add(elements: { data: Record<string, unknown>; classes?: string }[]): void {
    this.added = elements;
  }

  layout(options: { name: string; concentric?: (node: FakeTarget) => number; levelWidth?: () => number }) {
    this.layouts.push(options.name);
    return {
      run: () => {
        options.concentric?.({ data: () => 2 });
        options.concentric?.({ data: () => undefined });
        options.levelWidth?.();
      },
    };
  }

  fit(): void {
    this.fitted += 1;
  }

  zoom(level?: number): number {
    if (level !== undefined) this.at.zoom = level;
    return this.at.zoom;
  }

  pan(): { x: number; y: number } {
    return this.at.pan;
  }

  center(): void {}

  viewport(at: { zoom: number; pan: { x: number; y: number } }): void {
    this.at = { zoom: at.zoom, pan: { ...at.pan } };
  }

  style(style: unknown): void {
    this.styles.push(style);
  }

  destroy(): void {
    this.destroyed = true;
  }

  boxes: Record<string, { x1: number; y1: number; x2: number; y2: number }> = {};
  panned: { x: number; y: number }[] = [];

  panBy(by: { x: number; y: number }): void {
    this.panned.push(by);
  }

  getElementById(id: string) {
    return {
      empty: () => !this.added.some((element) => element.data.id === id),
      renderedBoundingBox: () => this.boxes[id] ?? { x1: 0, y1: 0, x2: 0, y2: 0 },
      classes: (classes: string) => {
        const found = this.added.find((element) => element.data.id === id);
        if (found) found.classes = classes;
      },
    };
  }

  node(id: string): FakeTarget {
    const found = this.added.find((element) => element.data.id === id)!;
    return { data: (key) => found.data[key] };
  }

  emit(event: string, target: unknown, selector: string | null = "node"): void {
    for (const handler of this.handlers.filter((one) => one.event === event && one.selector === selector)) handler.fn({ target });
  }

  ids(): string[] {
    return this.added.map((element) => String(element.data.id));
  }

  classesOf(id: string): string {
    return this.added.find((element) => element.data.id === id)?.classes ?? "";
  }
}

export function last(): FakeCy {
  return FakeCy.made.at(-1)!;
}
