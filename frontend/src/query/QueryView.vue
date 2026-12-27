<script setup lang="ts">
import { computed, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Button } from "@/components/ui/button";
import { useAgentStore } from "@/stores/agent";
import { OFFLINE } from "@/stores/console";
import { useQueryStore } from "@/stores/query";
import { useQuerySummaryStore } from "@/stores/querySummary";

import QueryActions from "./QueryActions.vue";
import QueryForm from "./QueryForm.vue";
import ResultList from "./ResultList.vue";
import RunAgain from "./RunAgain.vue";
import SavedBanner from "./SavedBanner.vue";
import SavedList from "./SavedList.vue";
import SummaryBox from "./SummaryBox.vue";
import { type Asked, parseQueryUrl, type QueryMode, toQueryUrl } from "./url";
import { type Collection, notesOf, rankedLine } from "./words";

const route = useRoute();
const router = useRouter();
const query = useQueryStore();
const summary = useQuerySummaryStore();
const agent = useAgentStore();
const url = computed(() => parseQueryUrl(route.query));
// An address may name a saved query alone.
const asked = computed<Asked>(() => {
  const { q, mode, collection, saved } = url.value;
  if (query.held === null || query.held.id !== saved) return { q, mode, collection };
  return { q: query.held.query, mode: query.held.mode, collection: query.held.collection?.slug ?? null };
});
let runsAgain = false;

// By name: the address changes to another view's before this one is taken away.
watch(
  () => [route.name, url.value.tab, url.value.q, url.value.mode, url.value.collection, url.value.saved] as const,
  async ([name, tab]) => {
    if (name !== "query" || tab === "saved") return;
    if (!query.holds(url.value)) await query.run(url.value);
    if (runsAgain && query.held !== null) await query.again();
    runsAgain = false;
  },
  { immediate: true },
);

async function ask(next: Asked): Promise<void> {
  const { q, mode, collection } = asked.value;
  if (q !== next.q || mode !== next.mode || collection !== next.collection) await router.push({ path: route.path, query: toQueryUrl({ ...next, tab: "new", saved: null }) });
  else if (query.held !== null) await query.again();
  else await query.run(url.value);
}

async function openSaved(row: { id: string; query: string; mode: QueryMode; collection: Collection }, again: boolean): Promise<void> {
  runsAgain = again;
  await router.push({ path: route.path, query: toQueryUrl({ q: row.query, mode: row.mode, collection: row.collection?.slug ?? null, tab: "new", saved: row.id }) });
}

function toPaper(citekey: string): void {
  const paper = document.querySelector<HTMLElement>(`[data-query-paper][data-citekey="${CSS.escape(citekey)}"]`)!;
  paper.scrollIntoView({ block: "start" });
  paper.querySelector<HTMLElement>("h3 a")!.focus({ preventScroll: true });
}
</script>

<template>
  <div data-query-page class="flex flex-col gap-3 text-sm">
    <SavedList v-if="url.tab === 'saved'" @open="openSaved($event, false)" @again="openSaved($event, true)" />
    <template v-else>
      <template v-if="query.held !== null && query.state === 'ready'">
        <RunAgain v-if="query.changes" :at="query.held.saved_at" :changes="query.changes" />
        <SavedBanner v-else :at="query.held.saved_at" :changed="query.held.changed" @again="query.again()" />
      </template>
      <QueryForm :asked="asked" @ask="ask" />
      <p v-if="query.state === 'loading'" data-query-busy role="status" class="text-muted-foreground">
        Searching…<template v-if="asked.mode === 'semantic'"> The first semantic search loads its models and takes about ten seconds.</template>
      </p>
      <p v-else-if="query.state === 'error'" role="alert">{{ query.problem }}</p>
      <div v-else-if="query.state === 'offline'" role="alert" class="flex items-center gap-2">
        <p>{{ OFFLINE }}</p>
        <Button size="sm" variant="outline" @click="query.run(url)">Try again</Button>
      </div>
      <template v-else-if="query.result">
        <QueryActions v-if="query.result.papers.length" />
        <SummaryBox
          v-if="summary.summary"
          :summary="summary.summary"
          :keys="query.result.papers.map((paper) => paper.citekey)"
          :saved="summary.filed"
          :waiting="agent.waiting"
          :cannot-ask="summary.cannotAsk"
          :said="query.result.papers.length ? 'query-cannot-ask' : undefined"
          @stop="agent.stop()"
          @again="summary.summarise()"
          @hide="summary.hide()"
          @paper="toPaper"
        />
        <div role="status" class="text-muted-foreground flex flex-col gap-1 text-xs">
          <p v-if="query.result.reason" data-query-reason class="text-foreground text-sm">{{ query.result.reason }}</p>
          <p v-else data-query-count>{{ rankedLine(query.result) }}</p>
          <p v-for="note in notesOf(query.result)" :key="note" data-query-note>{{ note }}</p>
        </div>
        <ResultList :papers="query.result.papers" :query="query.result.query" :mode="query.result.mode" :terms="query.result.terms" :ticked="query.ticked" @toggle="query.toggle" />
      </template>
    </template>
  </div>
</template>
