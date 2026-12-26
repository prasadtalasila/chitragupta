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
import { letGo } from "./letGo";
import { type Loaded, loaded, type Request } from "./loaded";

export type Column = "topic" | "papers" | "origin" | "role" | "links" | "drafts";

export interface Sort {
  column: Column;
  desc: boolean;
}

// What the topic's popup shows under its buttons.
export type Section = "papers" | "around";

export type Reach = "1" | "2";

export type Detail = "uncovered" | "answer" | "group" | "paper" | "topic";

export interface Viewport {
  zoom: number;
  pan: { x: number; y: number };
}

function viewOf<T extends DiscoverPayload>(view: T["view"]) {
  return (payload: DiscoverPayload): T => {
    if (payload.view !== view) throw new Error(`shape: ${payload.view}`);
    return payload as T;
  };
}

function discovered(ask: Ask): Promise<DiscoverPayload> {
  return logged("corpus discover", discover(ask), { open: false });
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
function loads(settings: TopicsSettings, section: Ref<Section | null>, reach: Ref<Reach>) {
  // Left out when every class is chosen, as `--origins` is left out.
  const origins = computed(() => (settings.origins.length === ORIGINS.length ? undefined : settings.origins.join(",")));
  const family = computed<Family | undefined>(() => (settings.families.length === 1 ? settings.families[0] : undefined));
  const asked = computed(() => answerAsk(settings, origins.value));
  return {
    // The request behind `answered`, as its key.
    askedFor: computed(() => keyOf(asked.value)),
    graph: loaded<TopicGraph>(() => ({ key: origins.value ?? "", run: () => getTopicGraph(origins.value) })),
    // Kept apart from the graph: what the drafts decided, never merged into the overlap or semantic numbers.
    use: loaded<DraftUse[]>(() => ({ key: "", run: getDraftUse })),
    cut: loaded(asking<DiscoverGroups>("groups", () => ({ groups: String(settings.groups), origins: origins.value }))),
    topic: loaded(asking<DiscoverTopic>("topic", () => (settings.sel ? { phrase: settings.sel, origins: origins.value } : null))),
    paper: loaded(asking<DiscoverPaper>("paper", () => (settings.paper ? { paper: settings.paper, origins: origins.value } : null))),
    bridges: loaded(asking<DiscoverCompare>("compare", () => (settings.open.length > 1 ? { compare: settings.open, origins: origins.value } : null))),
    around: loaded(asking<DiscoverHops>("hops", () => (section.value === "around" ? { phrase: settings.sel!, hops: reach.value, family: family.value, origins: origins.value } : null))),
    rings: loaded<DiscoverHops[]>(() => {
      if (!settings.pins.length) return null;
      const asks = settings.pins.map((pin) => ({ phrase: pin, hops: settings.hops, family: family.value, origins: origins.value }));
      return { key: keyOf({ asks }), run: () => Promise.all(asks.map((ask) => discovered(ask).then(viewOf<DiscoverHops>("hops")))) };
    }),
    answered: loaded<DiscoverPath | DiscoverWhy | DiscoverClusters>(() => {
      const found = asked.value;
      return found === null ? null : { key: keyOf(found.ask), run: () => discovered(found.ask).then(viewOf<DiscoverPath | DiscoverWhy | DiscoverClusters>(found.view)) };
    }),
  };
}

function prune(settings: TopicsSettings, graph: Loaded<TopicGraph>): { adopted(): void } {
  // A topic the Nodes choice took off the graph is unpinned, unselected and closed, as the canvas no longer draws it.
  watch(
    () => graph.value,
    (found) => {
      if (!found) return;
      const shown = new Set(found.topics.map((one) => one.label));
      const kept = (list: string[]) => list.filter((label) => shown.has(label));
      if (kept(settings.pins).length !== settings.pins.length) settings.pins = kept(settings.pins);
      if (kept(settings.open).length !== settings.open.length) settings.open = kept(settings.open);
    },
  );
  const topic = letGo(
    graph,
    (found) => new Set(found.topics.map((one) => one.label)),
    () => settings.sel,
    () => (settings.sel = null),
  );
  // The papers drawn: those of the topics opened.
  const paper = letGo(
    graph,
    (found) => new Set(found.topics.filter((one) => settings.open.includes(one.label)).flatMap((one) => one.members.map((member) => member.citekey))),
    () => settings.paper,
    () => Object.assign(settings, { sel: null, paper: null }),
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
  return {
    adopted(): void {
      topic.adopted();
      paper.adopted();
    },
  };
}

function setters(settings: TopicsSettings, group: Ref<string | null>, capped: Ref<boolean>, adopted: () => void) {
  return {
    adopt(next: TopicsSettings): void {
      if (next.sel !== settings.sel || next.paper !== settings.paper) group.value = null;
      Object.assign(settings, next);
      adopted();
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

// What the details show, in the order they are preferred: null when there is nothing to show.
function details(settings: TopicsSettings, { group, expanded, section }: { group: Ref<string | null>; expanded: Ref<string[]>; section: Ref<Section | null> }, { cut, answered, askedFor }: Pick<ReturnType<typeof loads>, "cut" | "answered" | "askedFor">) {
  // True in the Path and Disagreements views, which show the answer themselves.
  const answersBeside = ref(false);
  // The answer whose details were closed: the graph keeps its path until another is asked for.
  const dismissed = ref<string | null>(null);
  const chosenGroup = computed(() => cut.value?.groups.find((one) => one.label === group.value) ?? null);
  watch(chosenGroup, (found) => {
    if (found === null) group.value = null;
  });
  const detail = computed<Detail | null>(() => {
    if (!answersBeside.value && settings.answer === "uncovered") return "uncovered";
    if (!answersBeside.value && settings.answer !== null && answered.state !== "idle" && dismissed.value !== askedFor.value) return "answer";
    if (chosenGroup.value !== null) return "group";
    if (settings.paper !== null) return "paper";
    return settings.sel === null ? null : "topic";
  });
  function ask(answer: Answer | null): void {
    settings.answer = settings.answer === answer ? null : answer;
    dismissed.value = null;
  }
  // The choice under an answer goes too, or closing would open its details.
  function closeDetail(): void {
    if (detail.value === "uncovered") settings.answer = null;
    else if (detail.value === "answer") dismissed.value = askedFor.value;
    Object.assign(settings, { sel: null, paper: null });
    group.value = null;
  }
  // What the address does not hold is dropped with the page, so a later link opens as it says.
  function leave(): void {
    dismissed.value = null;
    group.value = null;
    section.value = null;
  }
  // The graph also draws a group open while the papers of one of its topics show, so closing it closes those.
  const groupOpen = computed(() => {
    const { label, members } = chosenGroup.value!;
    return expanded.value.includes(label) || members.some((member) => settings.open.includes(member));
  });
  function toggleGroup(): void {
    const { label, members } = chosenGroup.value!;
    if (!groupOpen.value) {
      expanded.value = [...expanded.value, label];
      return;
    }
    expanded.value = expanded.value.filter((one) => one !== label);
    settings.open = settings.open.filter((one) => !members.includes(one));
  }
  return { answersBeside, chosenGroup, detail, ask, closeDetail, leave, groupOpen, toggleGroup };
}

export const useTopicsStore = defineStore("topics", () => {
  const settings = reactive<TopicsSettings>(defaults());
  // Kept per view, outside the URL: the table's sort and the canvas's zoom and pan.
  const sort = ref<Sort>({ column: "topic", desc: false });
  const viewport = ref<Viewport | null>(null);
  const expanded = ref<string[]>([]);
  // A group box clicked on the canvas.
  const group = ref<string | null>(null);
  const capped = ref(false);
  const section = ref<Section | null>(null);
  const reach = ref<Reach>("1");
  // At once, so nothing is asked about a topic no longer chosen.
  watch([() => settings.sel, () => settings.paper], () => (section.value = null), { flush: "sync" });
  const loaded = loads(settings, section, reach);
  const { adopted } = prune(settings, loaded.graph);

  return { settings, sort, viewport, expanded, group, capped, section, reach, ...loaded, ...setters(settings, group, capped, adopted), ...details(settings, { group, expanded, section }, loaded) };
});
