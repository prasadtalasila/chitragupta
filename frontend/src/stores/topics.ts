import { defineStore } from "pinia";
import { computed, reactive, type Ref, ref, watch } from "vue";

import type { TopicGraph } from "@/api/generated/api/topic-graph";
import type {
  DiscoverClusters,
  DiscoverCompare,
  DiscoverGroups,
  DiscoverHops,
  DiscoverPaper,
  DiscoverPath,
  DiscoverPayload,
  DiscoverTopic,
  DiscoverWhy,
} from "@/api/generated/corpus/discover";
import { loadProblem } from "@/api/problems";
import { type Ask, discover, type DraftUse, getDraftUse, getTopicGraph } from "@/api/topics";
import {
  type Answer,
  defaults,
  type Family,
  FAMILIES,
  inflationOf,
  OPEN_CAP,
  type Origin,
  ORIGINS,
  type TopicsSettings,
} from "@/topics/query";

import { logged } from "./console";
import type { Region } from "./status";

export type Column = "topic" | "papers" | "origin" | "role" | "links" | "drafts";

export interface Sort {
  column: Column;
  desc: boolean;
}

export interface Viewport {
  zoom: number;
  pan: { x: number; y: number };
}

export interface Loaded<T> {
  value: T | null;
  state: Region;
  problem: string | null;
  retry(): void;
}

interface Request<T> {
  key: string;
  run: () => Promise<T>;
}

// The latest request's answer only: one asked for settings since changed is dropped.
function loaded<T>(ask: () => Request<T> | null): Loaded<T> {
  const value = ref<T | null>(null) as Ref<T | null>;
  const state = ref<Region>("idle");
  const problem = ref<string | null>(null);
  let ticket = 0;
  function start(): void {
    const request = ask();
    const mine = ++ticket;
    if (request === null) {
      value.value = null;
      state.value = "idle";
      return;
    }
    state.value = "loading";
    problem.value = null;
    request.run().then(
      (found) => {
        if (mine !== ticket) return;
        value.value = found;
        state.value = "ready";
      },
      (error: unknown) => {
        if (mine !== ticket) return;
        value.value = null;
        problem.value = loadProblem(error, "list");
        state.value = problem.value === null ? "offline" : "error";
      },
    );
  }
  watch(() => ask()?.key ?? null, start, { immediate: true });
  return reactive({ value, state, problem, retry: start }) as Loaded<T>;
}

function viewOf<T extends DiscoverPayload>(view: T["view"]) {
  return (payload: DiscoverPayload): T => {
    if (payload.view !== view) throw new Error(`shape: ${payload.view}`);
    return payload as T;
  };
}

function discovered(ask: Ask): Promise<DiscoverPayload> {
  return logged("corpus discover", discover(ask));
}

function keyOf(ask: unknown): string {
  return JSON.stringify(ask);
}

function choose<T extends string>(chosen: readonly T[], all: readonly T[], item: T, on: boolean): T[] | null {
  const next = all.filter((one) => (one === item ? on : chosen.includes(one)));
  return next.length ? next : null;
}

function asking<T extends DiscoverPayload>(view: T["view"], ask: () => Ask | null): () => Request<T> | null {
  return () => {
    const found = ask();
    return found === null ? null : { key: keyOf(found), run: () => discovered(found).then(viewOf<T>(view)) };
  };
}

// `--path` refuses `--origins`: the stored next-hop matrices span the whole graph.
function answerAsk(settings: TopicsSettings, origins: string | undefined): { view: "path" | "why" | "clusters"; ask: Ask } | null {
  const answer = settings.answer;
  if (answer === "grid") return { view: "clusters", ask: { clusters: "true", inflation: settings.inflation.toFixed(1), origins } };
  if (settings.pins.length !== 2) return null;
  if (answer === "why") return { view: "why", ask: { why: settings.pins, origins } };
  if (answer === "path-overlap" || answer === "path-semantic") return { view: "path", ask: { path: settings.pins, family: answer.slice(5) } };
  return null;
}

// Every answer the view shows, each asked of a route with the settings it depends on and nothing else.
function loads(settings: TopicsSettings) {
  // Left out when every class is chosen, as `--origins` is left out.
  const origins = computed(() => (settings.origins.length === ORIGINS.length ? undefined : settings.origins.join(",")));
  const family = computed<Family | undefined>(() => (settings.families.length === 1 ? settings.families[0] : undefined));
  return {
    graph: loaded<TopicGraph>(() => ({ key: origins.value ?? "", run: () => getTopicGraph(origins.value) })),
    // Kept apart from the graph: what the drafts decided, never merged into the overlap or semantic numbers.
    use: loaded<DraftUse[]>(() => ({ key: "", run: getDraftUse })),
    cut: loaded(asking<DiscoverGroups>("groups", () => ({ groups: String(settings.groups), origins: origins.value }))),
    topic: loaded(asking<DiscoverTopic>("topic", () => (settings.sel ? { phrase: settings.sel, origins: origins.value } : null))),
    paper: loaded(asking<DiscoverPaper>("paper", () => (settings.paper ? { paper: settings.paper, origins: origins.value } : null))),
    bridges: loaded(asking<DiscoverCompare>("compare", () => (settings.open.length > 1 ? { compare: settings.open, origins: origins.value } : null))),
    rings: loaded<DiscoverHops[]>(() => {
      if (!settings.pins.length) return null;
      const asks = settings.pins.map((pin) => ({ phrase: pin, hops: settings.hops, family: family.value, origins: origins.value }));
      return { key: keyOf({ asks }), run: () => Promise.all(asks.map((ask) => discovered(ask).then(viewOf<DiscoverHops>("hops")))) };
    }),
    answered: loaded<DiscoverPath | DiscoverWhy | DiscoverClusters>(() => {
      const found = answerAsk(settings, origins.value);
      return found === null ? null : { key: keyOf(found.ask), run: () => discovered(found.ask).then(viewOf<DiscoverPath | DiscoverWhy | DiscoverClusters>(found.view)) };
    }),
  };
}

function prune(settings: TopicsSettings, graph: Loaded<TopicGraph>): void {
  // A topic the Nodes choice took off the graph is unpinned, unselected and closed, as the canvas no longer draws it.
  watch(
    () => graph.value,
    (found) => {
      if (!found) return;
      const shown = new Set(found.topics.map((one) => one.label));
      const kept = (list: string[]) => list.filter((label) => shown.has(label));
      if (kept(settings.pins).length !== settings.pins.length) settings.pins = kept(settings.pins);
      if (kept(settings.open).length !== settings.open.length) settings.open = kept(settings.open);
      if (settings.sel !== null && !shown.has(settings.sel)) settings.sel = null;
    },
  );
  // An answer about a pair closes when the pair does; a path closes with its family.
  watch(
    () => [settings.pins.length, settings.families.join(",")] as const,
    () => {
      const answer = settings.answer;
      if ((answer === "why" || answer?.startsWith("path-")) && settings.pins.length !== 2) settings.answer = null;
      if (answer?.startsWith("path-") && !settings.families.includes(answer.slice(5) as Family)) settings.answer = null;
    },
  );
}

function setters(settings: TopicsSettings, group: Ref<string | null>, capped: Ref<boolean>) {
  return {
    adopt(next: TopicsSettings): void {
      Object.assign(settings, next);
    },
    togglePin(label: string): void {
      settings.pins = settings.pins.includes(label) ? settings.pins.filter((one) => one !== label) : [...settings.pins, label];
    },
    select(label: string | null): void {
      settings.sel = label;
      settings.paper = null;
      group.value = null;
    },
    selectGroup(label: string | null): void {
      group.value = label;
      settings.sel = null;
      settings.paper = null;
    },
    selectPaper(citekey: string | null): void {
      settings.paper = citekey;
      group.value = null;
    },
    ask(answer: Answer | null): void {
      settings.answer = settings.answer === answer ? null : answer;
    },
    // The last class or family left is refused: an empty canvas reads as an empty corpus.
    setOrigin(origin: Origin, on: boolean): boolean {
      const next = choose(settings.origins, ORIGINS, origin, on);
      if (next !== null) settings.origins = next;
      return next !== null;
    },
    setFamily(chosen: Family, on: boolean): boolean {
      const next = choose(settings.families, FAMILIES, chosen, on);
      if (next !== null) settings.families = next;
      return next !== null;
    },
    setGroups(count: number): void {
      settings.groups = Math.max(1, Math.round(count));
    },
    setInflation(value: number): void {
      settings.inflation = inflationOf(value);
    },
    // Papers show for three topics at a time; a fourth is refused, and the refusal said until the next change.
    toggleOpen(label: string): boolean {
      capped.value = !settings.open.includes(label) && settings.open.length >= OPEN_CAP;
      if (capped.value) return false;
      settings.open = settings.open.includes(label) ? settings.open.filter((one) => one !== label) : [...settings.open, label];
      return true;
    },
  };
}

export const useTopicsStore = defineStore("topics", () => {
  const settings = reactive<TopicsSettings>(defaults());
  // Kept per view, outside the URL: the table's sort and the canvas's zoom and pan.
  const sort = ref<Sort>({ column: "topic", desc: false });
  const viewport = ref<Viewport | null>(null);
  const expanded = ref<string[]>([]);
  // A group box clicked on the canvas: its members are listed in the details.
  const group = ref<string | null>(null);
  const capped = ref(false);
  const loaded = loads(settings);
  prune(settings, loaded.graph);

  function toggleExpanded(label: string): void {
    expanded.value = expanded.value.includes(label) ? expanded.value.filter((one) => one !== label) : [...expanded.value, label];
  }

  return { settings, sort, viewport, expanded, group, capped, ...loaded, ...setters(settings, group, capped), toggleExpanded };
});
