<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import { Button } from "@/components/ui/button";
import AroundBox from "@/graph/AroundBox.vue";
import { withShown } from "@/corpus/shown";
import ViewBar from "@/corpus/ViewBar.vue";
import { type CitationsView, corpusView } from "@/corpus/views";
import DetailPopup from "@/panes/DetailPopup.vue";
import PopupPaper from "@/panes/PopupPaper.vue";
import { usePopupPaper, withPaper } from "@/panes/usePopupPaper";
import { useCitationsStore } from "@/stores/citations";
import { OFFLINE } from "@/stores/console";
import { dayOf } from "@/versions/format";

import { linkedOf, offersFrom } from "./around";
import CitationDetails from "./CitationDetails.vue";
import CitationsTable from "./CitationsTable.vue";
import CitationsToolbar from "./CitationsToolbar.vue";
import { colourOf } from "./elements";
import GraphPanel from "./GraphPanel.vue";
import NoNetwork from "./NoNetwork.vue";
import { parseSettings, sameQuery, toSettingsQuery } from "./query";
import StartPanel from "./StartPanel.vue";
import { useShownCitation } from "./useShownCitation";

const props = defineProps<{ view: CitationsView }>();
const route = useRoute();
const router = useRouter();
const citations = useCitationsStore();
const { reading, back, leave } = usePopupPaper();
const { marked, prepare } = useShownCitation();
const toolbar = ref<InstanceType<typeof CitationsToolbar> | null>(null);
const answer = computed(() => (citations.drawing ? citations.graph : citations.shown));
const refused = computed(() => answer.value.state === "error");
const empty = computed(() => !citations.drawing && Boolean(citations.shown.value?.total) && !citations.shown.value!.papers.length);
// Drawn, and so asked for, only once there is a network.
const linked = computed(() => linkedOf(citations.whole.value as CitationsNetwork));
const offers = computed(() => offersFrom(linked.value, citations.settings.around));
const CHOSEN = ["bg-chosen-1", "bg-chosen-2", "bg-chosen-3", "bg-chosen-4", "bg-chosen-5", "bg-chosen-6"];
const chosen = computed(() => citations.settings.around.map((id, index) => ({ id, name: linked.value.find((each) => each.paper.id === id)?.paper.name ?? id, colour: CHOSEN[colourOf(index) - 1]! })));
// Nothing is chosen yet, so there is nothing to filter either.
const start = computed(() => citations.drawing && !citations.settings.around.length);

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
        <AroundBox v-if="linked.length" class="mb-2 shrink-0" label="Around" hint="Type a citekey, author or title…" more="Add a paper…" :chosen="chosen" :offers="offers" @add="citations.addAround" @remove="citations.removeAround" />
        <p v-if="citations.dropped.length" data-dropped role="status" class="bg-muted mb-2 shrink-0 rounded-md p-3 text-xs">{{ citations.dropped.join(", ") }} {{ citations.dropped.length === 1 ? "is" : "are" }} no longer in the network, and {{ citations.dropped.length === 1 ? "was" : "were" }} taken out of your choice.</p>
        <CitationsToolbar v-if="citations.newest && !start" ref="toolbar" :network="citations.newest" :clearable="!refused && !empty" />
        <div v-if="refused" class="mb-2 flex shrink-0 flex-col items-start gap-2">
          <p role="status">{{ answer.problem }}</p>
          <div class="flex gap-2">
            <Button variant="outline" size="sm" @click="toolbar?.clear()">Clear filters</Button>
            <Button variant="outline" size="sm" @click="citations.checkAgain()">Try again</Button>
          </div>
        </div>
        <div v-else-if="answer.state === 'offline'" class="mb-2 flex shrink-0 flex-col items-start gap-2">
          <p role="status">{{ OFFLINE }}</p>
          <Button variant="outline" size="sm" @click="answer.retry()">Try again</Button>
        </div>
        <StartPanel v-if="start" :linked="linked" />
        <div v-else-if="citations.graph.value" data-graph-panel class="flex min-h-[60dvh] flex-1 flex-col @2xl:min-h-80"><GraphPanel :network="citations.graph.value" @clear="toolbar?.clear()" /></div>
        <template v-else-if="citations.shown.value">
          <div v-if="empty" class="flex flex-col items-start gap-2">
            <p>No paper matches these filters.</p>
            <Button v-if="!refused" variant="outline" size="sm" @click="toolbar?.clear()">Clear filters</Button>
          </div>
          <CitationsTable v-else :network="citations.shown.value" />
        </template>
      </div>
      <template #details><CitationDetails v-if="citations.settings.sel !== null" :name="name" :graph="view === 'graph'" /></template>
      <template #paper><PopupPaper :citekey="reading!" :details="citations.settings.sel !== null" @back="back" /></template>
    </DetailPopup>
  </div>
</template>
