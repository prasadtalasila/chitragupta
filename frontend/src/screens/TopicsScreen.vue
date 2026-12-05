<script setup lang="ts">
import { computed, defineAsyncComponent, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import { useTopicsStore } from "@/stores/topics";
import GraphLegend from "@/topics/GraphLegend.vue";
import PairRow from "@/topics/PairRow.vue";
import { parseSettings, sameQuery, toSettingsQuery } from "@/topics/query";
import TopicDetails from "@/topics/TopicDetails.vue";
import TopicsTable from "@/topics/TopicsTable.vue";
import TopicsToolbar from "@/topics/TopicsToolbar.vue";
import ViewSwitch from "@/topics/ViewSwitch.vue";

// Its own chunk: cytoscape loads when the graph view first shows, never with the table.
const TopicsCanvas = defineAsyncComponent(() => import("@/topics/TopicsCanvas.vue"));

const OFFLINE = "The topic graph cannot load while the server is not answering.";

const route = useRoute();
const router = useRouter();
const topics = useTopicsStore();
const graphView = computed(() => route.meta.view === "graph");
const count = computed(() => topics.graph.value?.topics.length ?? null);
const chosen = computed(() => Boolean(topics.group || topics.settings.sel || topics.settings.paper || topics.settings.answer));

// The URL and the store hold one state: a link or a reload sets the store, and a change in either view sets the URL.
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
    if (!sameQuery(query, route.query)) void router.replace({ path: route.path, query });
  },
  { deep: true },
);

// Esc lets go of the latched topic; the type-ahead takes it first, and no pinned chip is touched.
function release(): void {
  topics.select(null);
}

// The sheet opens only by what is chosen, so the one change it reports is a close, which lets go of it.
function letGo(): void {
  topics.select(null);
  topics.ask(null);
}
</script>

<template>
  <ScreenLayout screen="topics" side-title="Details">
    <template #flex>
      <PaneSection pane="topics" :title="count === null ? 'Topics' : `Topics · ${count}`" lead>
        <template #end><ViewSwitch class="ms-auto" /></template>
        <div class="flex h-full min-h-0 flex-col">
          <div role="status" class="shrink-0">
            <p v-if="topics.graph.state === 'loading' && !topics.graph.value">Loading the topic graph…</p>
            <p v-else-if="topics.graph.state === 'error'" class="whitespace-pre-line">{{ topics.graph.problem }}</p>
            <p v-else-if="topics.graph.state === 'offline'">{{ OFFLINE }}</p>
          </div>
          <Button v-if="topics.graph.state === 'error' || topics.graph.state === 'offline'" variant="outline" size="sm" class="mt-2 self-start" @click="topics.graph.retry()">Try again</Button>
          <div v-if="topics.graph.value" class="flex min-h-0 flex-1 flex-col" @keydown.esc="release">
            <TopicsToolbar :graph="graphView" />
            <PairRow />
            <div v-if="graphView" class="flex min-h-64 flex-1 flex-col">
              <TopicsCanvas class="flex-1" />
              <GraphLegend />
            </div>
            <TopicsTable v-else />
          </div>
        </div>
      </PaneSection>
    </template>
    <template #side>
      <PaneSection pane="inspector" title="Details"><TopicDetails /></PaneSection>
    </template>
    <template #narrow>
      <PaneSection pane="topics" :title="count === null ? 'Topics' : `Topics · ${count}`" lead>
        <ViewSwitch class="mb-2 self-start" />
        <p v-if="topics.graph.state === 'loading' && !topics.graph.value" role="status">Loading the topic graph…</p>
        <template v-if="topics.graph.value">
          <TopicsToolbar :graph="graphView" />
          <PairRow />
          <div v-if="graphView" class="flex h-[60dvh] flex-col">
            <TopicsCanvas class="flex-1" />
          </div>
          <template v-else>
            <TopicsTable />
            <TopicDetails v-if="chosen" class="mt-3 border-t pt-3" />
          </template>
        </template>
      </PaneSection>
      <Sheet v-if="graphView" :open="chosen" @update:open="letGo">
        <SheetContent side="bottom" class="max-h-[60dvh] overflow-y-auto p-4">
          <SheetTitle>Details</SheetTitle>
          <SheetDescription class="sr-only">The chosen topic, group or answer.</SheetDescription>
          <TopicDetails />
        </SheetContent>
      </Sheet>
    </template>
  </ScreenLayout>
</template>
