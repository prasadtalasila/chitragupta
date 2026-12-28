<script setup lang="ts">
import { computed, defineAsyncComponent, onBeforeUnmount, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Button } from "@/components/ui/button";
import { withShown } from "@/corpus/shown";
import ViewBar from "@/corpus/ViewBar.vue";
import { type CitationsView, corpusView } from "@/corpus/views";
import DetailPopup from "@/panes/DetailPopup.vue";
import PopupPaper from "@/panes/PopupPaper.vue";
import { usePopupPaper, withPaper } from "@/panes/usePopupPaper";
import { useCitationsStore } from "@/stores/citations";
import { OFFLINE } from "@/stores/console";
import { useLayoutStore } from "@/stores/layout";
import { dayOf } from "@/versions/format";

import CitationDetails from "./CitationDetails.vue";
import CitationsLegend from "./CitationsLegend.vue";
import CitationsTable from "./CitationsTable.vue";
import CitationsToolbar from "./CitationsToolbar.vue";
import NoNetwork from "./NoNetwork.vue";
import { parseSettings, sameQuery, toSettingsQuery } from "./query";
import { useShownCitation } from "./useShownCitation";

// Its own chunk: cytoscape loads when the graph view first shows, never with the table.
const CitationsCanvas = defineAsyncComponent(() => import("./CitationsCanvas.vue"));

const props = defineProps<{ view: CitationsView }>();
const route = useRoute();
const router = useRouter();
const citations = useCitationsStore();
const layout = useLayoutStore();
const { reading, back, leave } = usePopupPaper();
const { marked, prepare } = useShownCitation();
const toolbar = ref<InstanceType<typeof CitationsToolbar> | null>(null);
const refused = computed(() => citations.shown.state === "error");
const empty = computed(() => Boolean(citations.shown.value?.total) && !citations.shown.value!.papers.length);

// The URL and the store hold one state: a link or a reload sets the store, and a change in any view sets the URL.
// The next screen's query arrives here before this one goes, and `sort` and `sel` are its keys too.
watch(
  () => route.query,
  (query) => {
    if (corpusView(route.meta.view).citations && !sameQuery(toSettingsQuery(citations.settings), query)) citations.adopt(parseSettings(query));
  },
  { immediate: true },
);
watch(
  () => toSettingsQuery(citations.settings),
  (query) => {
    if (!sameQuery(query, route.query)) void router.replace({ path: route.path, query: withShown(withPaper(query, route.query), route.query) });
  },
  { deep: true },
);
watch(
  () => props.view,
  (view) => (citations.drawing = view === "graph"),
  { immediate: true, flush: "sync" },
);
citations.enter();
prepare();
onBeforeUnmount(() => {
  if (!corpusView(route.meta.view).citations) citations.leave();
});

async function close(): Promise<void> {
  if (reading.value !== null) await leave();
  citations.select(null);
}

const name = computed(() => {
  const { sel } = citations.settings;
  const whole = citations.whole.value;
  return (whole?.view === "network" && whole.papers.find((paper) => paper.id === sel)?.name) || (sel ?? "");
});
</script>

<template>
  <div class="flex h-full min-h-0 flex-col" :data-citations-view="view">
    <ViewBar :current="corpusView(`citations-${view}`)" />
    <div role="status" class="shrink-0 empty:hidden">
      <p v-if="citations.whole.state === 'loading' && !citations.whole.value">Loading the citation network…</p>
      <p v-else-if="citations.whole.state === 'error'">{{ citations.whole.problem }}</p>
      <p v-else-if="citations.whole.state === 'offline'">{{ OFFLINE }}</p>
    </div>
    <Button v-if="citations.whole.state === 'error' || citations.whole.state === 'offline'" variant="outline" size="sm" class="mt-2 self-start" @click="citations.checkAgain()">Try again</Button>
    <NoNetwork v-if="citations.whole.value?.view === 'no_network'" :payload="citations.whole.value" />
    <DetailPopup v-else-if="citations.whole.value" :open="(citations.settings.sel !== null && marked === null) || reading !== null" :label="reading ?? name" :choice="citations.settings.sel ?? ''" :reading="reading" @close="close" @back="back">
      <div class="flex min-h-0 flex-1 flex-col">
        <p v-if="citations.newest?.stale" data-stale class="bg-muted mb-2 shrink-0 rounded-md p-3 text-xs">
          Built {{ citations.newest.built ? `${dayOf(citations.newest.built)} ` : "" }}from an older bibliography. Papers added since are not here. To rebuild:
          <code class="block font-mono">{{ citations.newest.build }}</code>
        </p>
        <CitationsToolbar v-if="citations.newest" ref="toolbar" :network="citations.newest" :clearable="!refused && !empty" />
        <div v-if="refused" class="mb-2 flex shrink-0 flex-col items-start gap-2">
          <p role="status">{{ citations.shown.problem }}</p>
          <div class="flex gap-2">
            <Button variant="outline" size="sm" @click="toolbar?.clear()">Clear filters</Button>
            <Button variant="outline" size="sm" @click="citations.checkAgain()">Try again</Button>
          </div>
        </div>
        <div v-else-if="citations.shown.state === 'offline'" class="mb-2 flex shrink-0 flex-col items-start gap-2">
          <p role="status">{{ OFFLINE }}</p>
          <Button variant="outline" size="sm" @click="citations.shown.retry()">Try again</Button>
        </div>
        <template v-if="citations.shown.value">
          <div v-if="empty" class="flex flex-col items-start gap-2">
            <p>No paper matches these filters.</p>
            <Button v-if="!refused" variant="outline" size="sm" @click="toolbar?.clear()">Clear filters</Button>
          </div>
          <CitationsTable v-else-if="view === 'table'" :network="citations.shown.value" />
          <div v-else :class="['flex flex-col', layout.tier === 'narrow' ? 'h-[60dvh]' : 'min-h-64 flex-1']">
            <CitationsCanvas class="flex-1" :whole="citations.whole.value" :shown="citations.shown.value" />
            <CitationsLegend :network="citations.whole.value" />
          </div>
        </template>
      </div>
      <template #details><CitationDetails v-if="citations.settings.sel !== null" :name="name" :graph="view === 'graph'" /></template>
      <template #paper><PopupPaper :citekey="reading!" :details="citations.settings.sel !== null" @back="back" /></template>
    </DetailPopup>
  </div>
</template>
