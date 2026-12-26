import { defineStore } from "pinia";
import { computed, reactive, ref, shallowRef, watch } from "vue";

import { getCitations, getCitationsPaper } from "@/api/citations";
import { Refusal } from "@/api/client";
import type { CitationsAbsent, CitationsNetwork, CitationsPaper, Preset } from "@/api/generated/corpus/citations";
import type { Placed } from "@/citations/places";
import { type CitationsSettings, defaults, nameOf } from "@/citations/query";
import { NAME } from "@/citations/values";

import { logged } from "./console";
import { letGo } from "./letGo";
import { type Loaded, loaded } from "./loaded";
import type { Viewport } from "./topics";

export type Section = "links";

export const GONE = "This paper is no longer in the network.";

function saidGone(error: unknown): never {
  if (error instanceof Refusal && error.refusal?.reason === "not_found") throw new Refusal(error.code, "", { ...error.refusal, message: GONE });
  throw error;
}

function loads(settings: CitationsSettings) {
  // False empties `whole`, and with it `shown` and `paper`, so a new visit asks them of the file as it is then.
  const inside = ref(false);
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
    const find = settings.find.trim();
    if (!settings.filters.length && !find && settings.sort === null) return null;
    return { filter: [...settings.filters], find: find || undefined, sort: settings.sort ?? undefined, desc: settings.desc ? "true" : undefined };
  });
  const shown: Loaded<CitationsNetwork> = loaded(
    () => {
      const [all, asking] = [network.value, ask.value];
      if (all === null) return null;
      const key = `${answers.value} ${JSON.stringify(asking)}`;
      if (asking === null) return { key, run: () => Promise.resolve(all) };
      const run = () => getCitations(asking).then((found) => present<CitationsNetwork>(found));
      return { key, run: () => logged("corpus citations", run(), { open: false, brief: (found) => `${found.papers.length} of ${found.total} papers` }) };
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
  return { adopted, inside, network, newest, whole, shown, paper };
}

export const useCitationsStore = defineStore("citations", () => {
  const settings = reactive<CitationsSettings>(defaults());
  // The canvas's zoom and pan, and where its papers stand, kept outside the URL.
  const viewport = ref<Viewport | null>(null);
  // The pane's width when the canvas last fitted itself to it; null once the person has moved the view.
  const fittedTo = ref<number | null>(null);
  const placed = shallowRef<Placed | null>(null);
  const { adopted, inside, newest, whole, shown, paper } = loads(settings);
  const names = computed(() => (newest.value?.fields ?? []).map((field) => field.name));
  // Grows when the settings are replaced as a whole, so text still being typed is dropped and not sent after them.
  const resets = ref(0);
  const section = ref<Section | null>(null);
  // The core's answer leaves out the chosen paper: a filter, or words to find, hide it.
  const hidden = computed(() => shown.state === "ready" && settings.sel !== null && !shown.value!.papers.some((one) => one.id === settings.sel));
  watch(() => settings.sel, () => (section.value = null), { flush: "sync" });

  return {
    settings,
    section,
    hidden,
    whole,
    shown,
    paper,
    newest,
    viewport,
    fittedTo,
    placed,
    resets,
    // Nothing is read before the group is entered, and a view a new width mounts again has not left it.
    enter(): void {
      inside.value = true;
    },
    leave(): void {
      inside.value = false;
      section.value = null;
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
      Object.assign(settings, { filters: [], find: "", ...(kept ? {} : { sort: null, desc: false }) });
      resets.value += 1;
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
