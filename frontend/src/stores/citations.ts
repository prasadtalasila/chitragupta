import { defineStore } from "pinia";
import { computed, reactive, ref, shallowRef, watch } from "vue";

import { getCitations, getCitationsPaper } from "@/api/citations";
import { Refusal } from "@/api/client";
import type { CitationsAbsent, CitationsNetwork, CitationsPaper, Preset } from "@/api/generated/corpus/citations";
import { type CitationsSettings, defaults, nameOf, type Side } from "@/citations/query";
import { NAME } from "@/citations/values";

import { logged } from "./console";
import { letGo } from "./letGo";
import { type Loaded, loaded } from "./loaded";

export type Section = "links";

export const GONE = "This paper is no longer in the network.";

function saidGone(error: unknown): never {
  if (error instanceof Refusal && error.refusal?.reason === "not_found") throw new Refusal(error.code, "", { ...error.refusal, message: GONE });
  throw error;
}

const counted = (found: CitationsNetwork) => `${found.papers.length} of ${found.around?.total ?? found.total} papers`;

function askOf(settings: CitationsSettings) {
  const find = settings.find.trim();
  const around = settings.around.length > 0;
  return {
    filter: settings.filters.length ? [...settings.filters] : undefined,
    find: find || undefined,
    around: around ? [...settings.around] : undefined,
    direction: around && settings.direction !== "both" ? settings.direction : undefined,
    min_cited_by: around && settings.minCitedBy > 1 ? String(settings.minCitedBy) : undefined,
    min_cites: around && settings.minCites > 1 ? String(settings.minCites) : undefined,
  };
}

function loads(settings: CitationsSettings) {
  // False empties `whole`, and with it `shown` and `paper`, so a new visit asks them of the file as it is then.
  const inside = ref(false);
  // Whether the graph is on screen: only the view shown asks for its papers.
  const drawing = ref(false);
  const answers = ref(0);
  const whole = loaded<CitationsAbsent | CitationsNetwork>(() => (inside.value ? { key: "", run: () => getCitations({}) } : null));
  // The importer may have rewritten the file, so what was read from the old one is asked again.
  watch(() => whole.value, () => (answers.value += 1), { flush: "sync" });
  const network = computed(() => (whole.value?.view === "network" ? whole.value : null));

  // The whole network, never a filtered answer: the details of a paper a filter hides are still true.
  const { adopted } = letGo(
    whole,
    (found) => (found.view === "network" ? new Set(found.papers.map((each) => each.id)) : null),
    () => settings.sel,
    () => (settings.sel = null),
  );

  // The file went after `whole` was read: reading it again shows the missing-file message.
  function present<T extends { view: string }>(found: T | CitationsAbsent): T {
    if (found.view !== "no_network") return found as T;
    whole.retry();
    throw new Error("the network file is gone");
  }

  const ask = computed(() => {
    const asking = { ...askOf(settings), sort: settings.sort ?? undefined, desc: settings.desc ? "true" : undefined };
    return Object.values(asking).some(Boolean) ? asking : null;
  });
  const shown: Loaded<CitationsNetwork> = loaded(
    () => {
      const [all, asking] = [network.value, ask.value];
      if (all === null || drawing.value) return null;
      const key = `${answers.value} ${JSON.stringify(asking)}`;
      if (asking === null) return { key, run: () => Promise.resolve(all) };
      const run = () => getCitations(asking).then((found) => present<CitationsNetwork>(found));
      return { key, run: () => logged("corpus citations", run(), { open: false, brief: counted }) };
    },
    { keep: true },
  );
  const graph: Loaded<CitationsNetwork> = loaded(
    () => {
      if (network.value === null || !drawing.value || !settings.around.length) return null;
      const asking = { ...askOf(settings), limit: settings.many === null ? undefined : String(settings.many) };
      const run = () => getCitations(asking).then((found) => present<CitationsNetwork>(found));
      return { key: `${answers.value} ${JSON.stringify(asking)}`, run: () => logged("corpus citations", run(), { open: false, brief: counted }) };
    },
    { keep: true },
  );
  const paper = loaded<CitationsPaper>(() => {
    const sel = settings.sel;
    if (network.value === null || sel === null) return null;
    return { key: `${answers.value} ${sel}`, run: () => getCitationsPaper(sel).then((found) => present<CitationsPaper>(found), saidGone) };
  });
  // Either may be the newer reading of the file: a filtered answer after a rebuild, or `whole` read again.
  const newest = shallowRef<CitationsNetwork | null>(null);
  watch(network, (found) => (newest.value = found), { flush: "sync" });
  watch(() => shown.value, (found) => (newest.value = found ?? newest.value), { flush: "sync" });
  watch(() => graph.value, (found) => (newest.value = found ?? network.value ?? newest.value), { flush: "sync" });
  // The importer rewrote the file after `whole` was read, so the names and what a search offers are behind the graph.
  watch(
    () => graph.value,
    (found) => {
      const known = new Set(network.value?.papers.map((each) => each.id));
      if (found?.papers.some((each) => !known.has(each.id))) whole.retry();
    },
  );
  return { adopted, inside, drawing, newest, whole, shown, graph, paper };
}

export const useCitationsStore = defineStore("citations", () => {
  const settings = reactive<CitationsSettings>(defaults());
  // How much + and − have drawn out the citation axis.
  const stretch = ref(1);
  // Where the graph was scrolled to, for the papers it was drawn around, kept outside the URL.
  const scrolled = ref<{ around: string; left: number; top: number } | null>(null);
  const { adopted, inside, drawing, newest, whole, shown, graph, paper } = loads(settings);
  const names = computed(() => (newest.value?.fields ?? []).map((field) => field.name));
  // Grows when the settings are replaced as a whole, so text still being typed is dropped and not sent after them.
  const resets = ref(0);
  const section = ref<Section | null>(null);
  // The core's answer leaves out the selected paper: a filter, words to find, or what the graph draws.
  const hidden = computed(() => {
    const now = drawing.value ? graph : shown;
    return now.state === "ready" && settings.sel !== null && !now.value!.papers.some((one) => one.id === settings.sel);
  });
  const narrowed = computed(() => settings.around.length > 0 && (settings.direction !== "both" || settings.minCitedBy > 1 || settings.minCites > 1));
  // Papers the network no longer has, taken out of the choice and named once.
  const dropped = ref<string[]>([]);
  watch(
    () => (graph.value ?? shown.value)?.around?.missing,
    (missing) => {
      if (!missing?.length) return;
      settings.around = settings.around.filter((one) => !missing.includes(one));
      dropped.value = missing;
    },
  );
  watch(() => settings.sel, () => (section.value = null), { flush: "sync" });

  return {
    settings,
    section,
    hidden,
    narrowed,
    whole,
    shown,
    paper,
    newest,
    graph,
    drawing,
    dropped,
    stretch,
    scrolled,
    resets,
    // Nothing is read before the group is entered, and a view a new width mounts again has not left it.
    enter(): void {
      inside.value = true;
    },
    leave(): void {
      inside.value = false;
      section.value = null;
      dropped.value = [];
      adopted();
    },
    checkAgain(): void {
      whole.retry();
    },
    adopt(next: CitationsSettings): void {
      Object.assign(settings, next);
      adopted();
      resets.value += 1;
    },
    setFilter(name: string, values: readonly string[]): void {
      const declared = [name, ...names.value];
      settings.filters = [...settings.filters.filter((each) => nameOf(each, declared) !== name), ...values.map((value) => `${name}:${value}`)];
    },
    dropFilters(expressions: readonly string[]): void {
      settings.filters = settings.filters.filter((each) => !expressions.includes(each));
    },
    applyPreset(name: Preset["name"]): void {
      const preset = newest.value?.presets.find((each) => each.name === name);
      if (!preset) return;
      Object.assign(settings, { filters: [...preset.filters], find: "", sort: preset.sort, desc: preset.desc });
      resets.value += 1;
    },
    dropFind(): void {
      settings.find = "";
      resets.value += 1;
    },
    // A refusal may be the sort's, so the sort goes with the filters; else only one the network lacks does.
    clearFilters(): void {
      const kept = shown.state !== "error" && (settings.sort === NAME || names.value.includes(settings.sort ?? ""));
      Object.assign(settings, { filters: [], find: "", direction: "both", minCitedBy: 1, minCites: 1, ...(kept ? {} : { sort: null, desc: false }) });
      resets.value += 1;
    },
    addAround(id: string): void {
      dropped.value = [];
      if (!settings.around.includes(id)) settings.around = [...settings.around, id];
    },
    removeAround(id: string): void {
      dropped.value = [];
      settings.around = settings.around.filter((one) => one !== id);
    },
    // The last direction left is refused: a graph of the chosen papers alone says nothing.
    setDirection(side: Side, on: boolean): boolean {
      const other: Side = side === "cites" ? "cited-by" : "cites";
      if (!on && settings.direction === side) return false;
      if (on && settings.direction === other) settings.direction = "both";
      else if (!on) settings.direction = other;
      return true;
    },
    setMany(many: number | null): void {
      settings.many = many;
    },
    // `first`: whether a first click on this name runs highest first; the next one reverses the sort last asked for.
    sortBy(name: string, first: boolean): void {
      const now = settings.sort === null ? shown.value : settings;
      Object.assign(settings, { sort: name, desc: now?.sort === name ? !now.desc : first });
    },
    select(id: string | null): void {
      settings.sel = id;
    },
  };
});
