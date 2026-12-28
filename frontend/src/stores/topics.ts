import { defineStore } from "pinia";
import { computed, reactive, type Ref, ref, watch } from "vue";

import {
  type Answer,
  defaults,
  type Family,
  FAMILIES,
  inflationOf,
  type Origin,
  ORIGINS,
  type TopicsSettings,
} from "@/topics/query";

import { letGo } from "./letGo";
import { type Loads, loads } from "./topicsLoads";

export type Column = "topic" | "papers" | "origin" | "role" | "links" | "drafts";

export interface Sort {
  column: Column;
  desc: boolean;
}

export type Detail = "uncovered" | "answer" | "group" | "link" | "topic";

// `of`: what was drawn, since zoom and pan mean nothing for another drawing.
export interface Viewport {
  of: string;
  zoom: number;
  pan: { x: number; y: number };
}

// More topics than this side by side, each in its own box, cannot be read.
export const OPEN_ALL_MOST = 60;

function choose<T extends string>(chosen: readonly T[], all: readonly T[], item: T, on: boolean): T[] | null {
  const next = all.filter((one) => (one === item ? on : chosen.includes(one)));
  return next.length ? next : null;
}

function prune(settings: TopicsSettings, { graph, whole, around, near }: Pick<Loads, "graph" | "whole" | "around" | "near">, dropped: Ref<string[]>): { adopted(): void } {
  // A pinned topic stays whatever the filters, and goes only with the topic itself: an enrich, or an old address.
  function drop(gone: readonly string[]): void {
    if (!gone.length) return;
    settings.pins = settings.pins.filter((label) => !gone.includes(label));
    dropped.value = [...gone];
  }
  watch(
    () => [whole.value, settings.pins] as const,
    ([found]) => {
      if (!found) return;
      const known = new Set(found.topics.map((one) => one.label));
      drop(settings.pins.filter((label) => !known.has(label)));
    },
  );
  watch(() => (around.value ?? near.value)?.missing, (missing) => drop(missing ?? []));
  const topic = letGo(
    graph,
    (found) => new Set([...found.topics.map((one) => one.label), ...settings.pins]),
    () => settings.sel,
    () => (settings.sel = null),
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
  return topic;
}

function setters(settings: TopicsSettings, group: Ref<string | null>, dropped: Ref<string[]>, adopted: () => void) {
  return {
    adopt(next: TopicsSettings): void {
      if (next.sel !== settings.sel || next.link !== null) group.value = null;
      Object.assign(settings, next);
      adopted();
    },
    togglePin(label: string): void {
      dropped.value = [];
      settings.pins = settings.pins.includes(label) ? settings.pins.filter((one) => one !== label) : [...settings.pins, label];
      settings.grouped = false;
    },
    select(label: string | null): void {
      Object.assign(settings, { sel: label, link: null });
      group.value = null;
    },
    selectGroup(label: string | null): void {
      group.value = label;
      Object.assign(settings, { sel: null, link: null });
    },
    chooseLink(a: string, b: string): void {
      Object.assign(settings, { sel: null, link: [a, b] });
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
    setPapers(count: number): void {
      settings.papers = Math.max(1, Math.round(count) || 1);
    },
    setMany(many: number | null): void {
      settings.many = many;
    },
    setGroups(count: number): void {
      settings.groups = Math.max(1, Math.round(count));
    },
    setInflation(value: number): void {
      settings.inflation = inflationOf(value);
    },
    clearFilters(): void {
      const { hops, origins, families, papers } = defaults();
      Object.assign(settings, { hops, origins, families, papers });
    },
    openAll(): void {
      settings.opened = "all";
    },
    closeAll(): void {
      settings.opened = [];
    },
  };
}

// What the details show, in the order they are preferred: null when there is nothing to show.
function details(settings: TopicsSettings, group: Ref<string | null>, { cut, answered, askedFor, whole }: Pick<Loads, "cut" | "answered" | "askedFor" | "whole">) {
  // True in the Path and Disagreements views, which show the answer themselves.
  const answersBeside = ref(false);
  // The answer whose details were closed: the graph keeps its path until another is asked for.
  const dismissed = ref<string | null>(null);
  const chosenGroup = computed(() => cut.value?.groups.find((one) => one.label === group.value) ?? null);
  watch(chosenGroup, (found) => {
    if (found === null) group.value = null;
  });
  // The two topics of the chosen link and how they are linked, in the kinds the Links filter keeps; null once they are not.
  const chosenLink = computed(() => {
    const [a, b] = settings.link ?? [];
    const found = whole.value;
    if (a === undefined || found === null) return null;
    const joins = (edge: { a: string; b: string }) => (edge.a === a && edge.b === b) || (edge.a === b && edge.b === a);
    const overlap = settings.families.includes("overlap") ? found.edges_overlap.find(joins) : undefined;
    const semantic = settings.families.includes("semantic") ? found.edges_semantic.find(joins) : undefined;
    return overlap || semantic ? { a, b: b!, overlap: overlap ?? null, semantic: semantic ?? null } : null;
  });
  watch(
    () => [settings.link, whole.value, chosenLink.value] as const,
    ([link, found, linked]) => {
      if (link !== null && found !== null && linked === null) settings.link = null;
    },
  );
  const detail = computed<Detail | null>(() => {
    if (!answersBeside.value && settings.answer === "uncovered") return "uncovered";
    if (!answersBeside.value && settings.answer !== null && answered.state !== "idle" && dismissed.value !== askedFor.value) return "answer";
    if (chosenGroup.value !== null) return "group";
    if (chosenLink.value !== null) return "link";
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
    Object.assign(settings, { sel: null, link: null });
    group.value = null;
  }
  const groupOpen = computed(() => settings.opened === "all" || settings.opened.includes(chosenGroup.value!.label));
  function toggleGroup(): void {
    const { label } = chosenGroup.value!;
    const open = settings.opened === "all" ? cut.value!.groups.map((one) => one.label) : settings.opened;
    settings.opened = groupOpen.value ? open.filter((one) => one !== label) : [...open, label];
  }
  return { answersBeside, dismissed, chosenGroup, chosenLink, detail, ask, closeDetail, groupOpen, toggleGroup };
}

export const useTopicsStore = defineStore("topics", () => {
  const settings = reactive<TopicsSettings>(defaults());
  // Kept per view, outside the URL: the table's sort and the canvas's zoom and pan.
  const sort = ref<Sort>({ column: "topic", desc: false });
  const viewport = ref<Viewport | null>(null);
  // A group box clicked on the canvas.
  const group = ref<string | null>(null);
  // Pinned topics the graph no longer has, taken out of the choice and named once.
  const dropped = ref<string[]>([]);
  const found = loads(settings);
  const { adopted } = prune(settings, found, dropped);
  const { dismissed, ...shown } = details(settings, group, found);
  const filtered = computed(() => settings.hops !== "1" || settings.papers > 1 || settings.origins.length < ORIGINS.length || settings.families.length < FAMILIES.length);

  // What the address does not hold is dropped with the page, so a later link opens as it says.
  function leave(): void {
    dismissed.value = null;
    group.value = null;
    dropped.value = [];
    found.showing.value = null;
  }

  return { settings, sort, viewport, group, dropped, filtered, leave, ...found, ...setters(settings, group, dropped, adopted), ...shown };
});
