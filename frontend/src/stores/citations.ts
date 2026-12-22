import { defineStore } from "pinia";
import { computed, reactive, ref, watch } from "vue";

import { getCitations, getCitationsPaper } from "@/api/citations";
import { Refusal } from "@/api/client";
import type { CitationsAbsent, CitationsNetwork, CitationsPaper, Preset } from "@/api/generated/corpus/citations";
import { type CitationsSettings, defaults, nameOf } from "@/citations/query";
import { NAME } from "@/citations/values";

import { logged } from "./console";
import { type Loaded, loaded } from "./loaded";
import type { Viewport } from "./topics";

const GONE = "This paper is no longer in the network.";

function saidGone(error: unknown): never {
  if (error instanceof Refusal && error.refusal?.reason === "not_found") throw new Refusal(error.code, "", { ...error.refusal, message: GONE });
  throw error;
}

function loads(settings: CitationsSettings) {
  const visits = ref(0);
  const answers = ref(0);
  const whole = loaded<CitationsAbsent | CitationsNetwork>(() => (visits.value ? { key: String(visits.value), run: () => getCitations({}) } : null));
  // The importer may have rewritten the file, so what was read from the old one is asked again.
  watch(() => whole.value, () => (answers.value += 1), { flush: "sync" });
  const network = computed(() => (whole.value?.view === "network" ? whole.value : null));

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
  return { visits, network, whole, shown, paper };
}

export const useCitationsStore = defineStore("citations", () => {
  const settings = reactive<CitationsSettings>(defaults());
  // The canvas's zoom and pan, kept outside the URL.
  const viewport = ref<Viewport | null>(null);
  const { visits, network, whole, shown, paper } = loads(settings);
  let inside = false;
  const names = computed(() => (network.value?.fields ?? []).map((field) => field.name));

  return {
    settings,
    whole,
    shown,
    paper,
    viewport,
    // Nothing is read before the group is entered, and a view a new width mounts again has not left it.
    enter(): void {
      if (!inside) visits.value += 1;
      inside = true;
    },
    leave(): void {
      inside = false;
    },
    checkAgain(): void {
      whole.retry();
    },
    adopt(next: CitationsSettings): void {
      Object.assign(settings, next);
    },
    setFilter(name: string, values: readonly string[]): void {
      const declared = [name, ...names.value];
      settings.filters = [...settings.filters.filter((each) => nameOf(each, declared) !== name), ...values.map((value) => `${name}:${value}`)];
    },
    applyPreset(name: Preset["name"]): void {
      const preset = network.value?.presets.find((each) => each.name === name);
      if (preset) Object.assign(settings, { filters: [...preset.filters], sort: preset.sort, desc: preset.desc });
    },
    // A sort the network lacks is refused as a filter is, so it goes too.
    clearFilters(): void {
      const kept = settings.sort === NAME || names.value.includes(settings.sort ?? "");
      Object.assign(settings, { filters: [], find: "", ...(kept ? {} : { sort: null, desc: false }) });
    },
    sortBy(name: string, desc: boolean): void {
      Object.assign(settings, { sort: name, desc });
    },
    select(id: string | null): void {
      settings.sel = id;
    },
  };
});
