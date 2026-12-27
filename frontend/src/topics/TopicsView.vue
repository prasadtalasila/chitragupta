<script setup lang="ts">
import { computed, defineAsyncComponent, onBeforeUnmount, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Button } from "@/components/ui/button";
import { withShown } from "@/corpus/shown";
import ViewBar from "@/corpus/ViewBar.vue";
import { type TopicsView, corpusView } from "@/corpus/views";
import DetailPopup from "@/panes/DetailPopup.vue";
import PopupPaper from "@/panes/PopupPaper.vue";
import { usePopupPaper, withPaper } from "@/panes/usePopupPaper";
import RunsView from "@/runs/RunsView.vue";
import { useLayoutStore } from "@/stores/layout";
import { useTopicsStore } from "@/stores/topics";

import AnswerCard from "./AnswerCard.vue";
import GraphLegend from "./GraphLegend.vue";
import PairRow from "./PairRow.vue";
import { parseSettings, sameQuery, toSettingsQuery } from "./query";
import TopicDetails from "./TopicDetails.vue";
import TopicSearch from "./TopicSearch.vue";
import TopicsTable from "./TopicsTable.vue";
import TopicsToolbar from "./TopicsToolbar.vue";
import { useShownTopic } from "./useShownTopic";

// Its own chunk: cytoscape loads when the graph view first shows, never with the table.
const TopicsCanvas = defineAsyncComponent(() => import("./TopicsCanvas.vue"));

const OFFLINE = "The topic graph cannot load while the server is not answering.";
const SEED_TOPICS = ["GET /api/corpus/topics"] as const;

const props = defineProps<{ view: TopicsView }>();
const route = useRoute();
const router = useRouter();
const layout = useLayoutStore();
const topics = useTopicsStore();
const { reading, back, leave } = usePopupPaper();
const { marked } = useShownTopic();
const pathAnswer = computed(() => {
  const answer = topics.settings.answer;
  return (answer === "why" || answer?.startsWith("path-")) && topics.answered.state !== "idle";
});

// The URL and the store hold one state: a link or a reload sets the store, and a change in any view sets the URL.
watch(
  () => route.query,
  (query) => {
    const wanted = parseSettings(query);
    if (JSON.stringify(toSettingsQuery(wanted)) !== JSON.stringify(toSettingsQuery(topics.settings))) topics.adopt(wanted);
  },
  { immediate: true },
);
watch(
  () => toSettingsQuery(topics.settings),
  (query) => {
    if (!sameQuery(query, route.query)) void router.replace({ path: route.path, query: withShown(withPaper(query, route.query), route.query) });
  },
  { deep: true },
);
// The Disagreements view is the grid's: it asks for it on arriving.
watch(
  () => [props.view, topics.settings.answer] as const,
  ([view, answer]) => {
    if (view === "disagreements" && answer !== "grid") topics.ask("grid");
  },
  { immediate: true },
);

watch(
  () => props.view === "path" || props.view === "disagreements",
  (beside) => (topics.answersBeside = beside),
  { immediate: true },
);

const label = computed(() => {
  if (topics.detail === "uncovered") return "Uncovered papers";
  if (topics.detail === "answer") return topics.settings.answer === "grid" ? "Disagreements" : topics.settings.pins.join(" and ");
  return topics.group ?? topics.settings.paper ?? topics.settings.sel ?? "";
});
const choice = computed(() => [topics.detail, topics.settings.answer, label.value].join(" "));

// The paper first: the address keeps it over a closing that leaves the choice as it was. With no details behind it,
// closing the paper is going back.
async function close(): Promise<void> {
  if (topics.detail === null) return back();
  if (reading.value !== null) await leave();
  topics.closeDetail();
}

// A view a new width mounts again has not left the page.
onBeforeUnmount(() => {
  if (!corpusView(route.meta.view).topics) topics.leave();
});
</script>

<template>
  <div class="flex h-full min-h-0 flex-col" :data-topics-view="view">
    <ViewBar :current="corpusView(`topics-${view}`)" />
    <div role="status" class="shrink-0 empty:hidden">
      <p v-if="topics.graph.state === 'loading' && !topics.graph.value">Loading the topic graph…</p>
      <p v-else-if="topics.graph.state === 'error'" class="whitespace-pre-line">{{ topics.graph.problem }}</p>
      <p v-else-if="topics.graph.state === 'offline'">{{ OFFLINE }}</p>
    </div>
    <Button v-if="topics.graph.state === 'error' || topics.graph.state === 'offline'" variant="outline" size="sm" class="mt-2 self-start" @click="topics.graph.retry()">Try again</Button>
    <DetailPopup v-if="topics.graph.value" :open="(topics.detail !== null && marked === null) || reading !== null" :label="reading ?? label" :choice="choice" :reading="reading" @close="close" @back="back">
      <div class="flex min-h-0 flex-1 flex-col">
        <template v-if="view === 'table' || view === 'graph'">
          <TopicsToolbar :graph="view === 'graph'" />
          <PairRow />
        </template>
        <div v-if="view === 'graph'" :class="['flex flex-col', layout.tier === 'narrow' ? 'h-[60dvh]' : 'min-h-64 flex-1']">
          <TopicsCanvas class="flex-1" />
          <GraphLegend />
        </div>
        <template v-else-if="view === 'table'">
          <TopicsTable />
          <details data-seed-topics class="mt-3 border-t pt-3">
            <summary class="cursor-pointer text-sm font-semibold">Seed topic matches</summary>
            <p class="text-muted-foreground my-2 text-xs">Which papers each hand-authored seed topic matched. The answer goes to the console.</p>
            <RunsView :runs="SEED_TOPICS" :fixed="{}" title="Seed topic matches" />
          </details>
        </template>
        <template v-else-if="view === 'path'">
          <p class="text-muted-foreground pb-2 text-xs">Pin two topics, here or in the table, then ask for the path between them or why they share no edge.</p>
          <div class="flex shrink-0 flex-wrap items-center gap-2 pb-2"><TopicSearch suggest /></div>
          <PairRow path />
          <AnswerCard v-if="pathAnswer" class="mt-3" />
          <p v-else-if="topics.settings.pins.length === 2" data-path-hint class="text-muted-foreground mt-3">Choose what to ask about the pair.</p>
        </template>
        <AnswerCard v-else-if="topics.answered.state !== 'idle'" />
      </div>
      <template #details><TopicDetails v-if="topics.detail !== null" :graph="view === 'graph'" /></template>
      <template #paper><PopupPaper :citekey="reading!" :details="topics.detail !== null" @back="back" /></template>
    </DetailPopup>
  </div>
</template>
