<script setup lang="ts">
import { computed, defineAsyncComponent, onBeforeUnmount, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Button } from "@/components/ui/button";
import AroundBox from "@/graph/AroundBox.vue";
import { withShown } from "@/corpus/shown";
import ViewBar from "@/corpus/ViewBar.vue";
import { type TopicsView, corpusView } from "@/corpus/views";
import DetailPopup from "@/panes/DetailPopup.vue";
import PopupPaper from "@/panes/PopupPaper.vue";
import { usePopupPaper, withPaper } from "@/panes/usePopupPaper";
import RunsView from "@/runs/RunsView.vue";
import { useTopicsStore } from "@/stores/topics";

import AnswerCard from "./AnswerCard.vue";
import GraphLegend from "./GraphLegend.vue";
import PairRow from "./PairRow.vue";
import { matches } from "./rows";
import { parseSettings, sameQuery, toSettingsQuery } from "./query";
import TopicDetails from "./TopicDetails.vue";
import TopicSearch from "./TopicSearch.vue";
import TopicsStart from "./TopicsStart.vue";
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
const topics = useTopicsStore();
const { reading, back, leave } = usePopupPaper();
const { marked, prepare } = useShownTopic();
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

watch(
  () => props.view,
  (view) => (topics.showing = view === "table" || view === "graph" ? view : null),
  { immediate: true, flush: "sync" },
);
prepare();

const pins = computed(() => topics.settings.pins.map((pin) => ({ id: pin, name: pin })));
const aroundFailed = computed(() => [topics.around, topics.near].find((each) => each.state === "error" || each.state === "offline") ?? null);
const start = computed(() => props.view === "graph" && !topics.settings.pins.length && !topics.settings.grouped);
// Topics whose name or keywords hold what is typed, those named so first, and not pinned yet.
function offers(text: string) {
  const named = (name: string) => Number(name.toLocaleLowerCase().includes(text.toLocaleLowerCase()));
  return topics.whole.value!.topics
    .filter((topic) => !topics.settings.pins.includes(topic.label) && matches(topic, text))
    .sort((a, b) => named(b.label) - named(a.label) || b.members.length - a.members.length)
    .map((topic) => ({ id: topic.label, name: topic.label, note: `${topic.members.length} paper${topic.members.length === 1 ? "" : "s"}` }));
}

const label = computed(() => {
  if (topics.detail === "uncovered") return "Uncovered papers";
  if (topics.detail === "answer") return topics.settings.answer === "grid" ? "Disagreements" : topics.settings.pins.join(" and ");
  return topics.group ?? topics.settings.link?.join(" and ") ?? topics.settings.sel ?? "";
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
          <AroundBox class="mb-2 shrink-0" label="Around" hint="Type a topic…" more="Add a topic…" :chosen="pins" :offers="offers" @add="topics.togglePin" @remove="topics.togglePin" />
          <p v-if="topics.dropped.length" data-dropped role="status" class="bg-muted mb-2 shrink-0 rounded-md p-3 text-xs">{{ topics.dropped.join(", ") }} {{ topics.dropped.length === 1 ? "is" : "are" }} no longer in the graph, and {{ topics.dropped.length === 1 ? "was" : "were" }} taken out of your choice.</p>
          <TopicsToolbar v-if="!start" :graph="view === 'graph'" />
          <div v-if="aroundFailed" class="mb-2 flex shrink-0 flex-col items-start gap-2">
            <p role="status">{{ aroundFailed.problem ?? OFFLINE }}</p>
            <Button variant="outline" size="sm" @click="aroundFailed.retry()">Try again</Button>
          </div>
        </template>
        <TopicsStart v-if="start" />
        <div v-else-if="view === 'graph'" class="flex min-h-[60dvh] flex-1 flex-col @2xl:min-h-80">
          <template v-if="topics.settings.grouped || topics.around.value">
            <TopicsCanvas class="flex-1" />
            <GraphLegend />
          </template>
          <p v-else-if="!aroundFailed" role="status">Looking for the topics around your choice…</p>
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
          <PairRow />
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
