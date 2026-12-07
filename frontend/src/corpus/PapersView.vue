<script setup lang="ts">
import { computed, watch } from "vue";
import { useRoute } from "vue-router";

import { Button } from "@/components/ui/button";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { countLine } from "@/explorer/columns";
import DetailPane from "@/explorer/DetailPane.vue";
import ExplorerSearch from "@/explorer/ExplorerSearch.vue";
import { parseQuery } from "@/explorer/query";
import ResultCards from "@/explorer/ResultCards.vue";
import ResultsTable from "@/explorer/ResultsTable.vue";
import SplitPane from "@/outline/SplitPane.vue";
import { useExplorerStore } from "@/stores/explorer";
import { useLayoutStore } from "@/stores/layout";
import { useStatusStore } from "@/stores/status";

const OFFLINE = "The corpus cannot load while the server is not answering.";

// `ledger`: every paper, with no query to search by.
const props = defineProps<{ ledger: boolean }>();
const route = useRoute();
const explorer = useExplorerStore();
const layout = useLayoutStore();
const status = useStatusStore();
const fill = useFillPrompt();
const author = computed(() => explorer.query.author);
const detailShown = computed(() => route.query.view === "detail" && explorer.selected !== null);
const count = computed(() => countLine(explorer.rows.length, status.summary?.total ?? null, explorer.query.sort));

watch(
  () => route.query,
  (query) => {
    const state = parseQuery(query);
    explorer.show(props.ledger ? { ...state, q: "", in: "all", sort: state.sort === "match" ? "citekey" : state.sort } : state);
  },
  { immediate: true },
);

function askAboutAuthor(): void {
  const keys = explorer.rows.map((row) => `- ${row.citekey}`).join("\n");
  void fill(`Papers by ${author.value} in the corpus:\n\n${keys}\n\n`, "Author's papers added to the prompt");
}
</script>

<template>
  <div v-if="layout.tier === 'narrow' && detailShown" class="flex flex-col">
    <DetailPane back />
  </div>
  <div v-else-if="layout.tier === 'narrow'" class="flex flex-col">
    <ExplorerSearch :query="!ledger" />
    <div role="status" class="pb-2">
      <p v-if="explorer.state === 'loading' && !explorer.rows.length">Finding papers…</p>
      <p v-else-if="explorer.state === 'error'">{{ explorer.problem }}</p>
      <p v-else-if="explorer.state === 'offline'">{{ OFFLINE }}</p>
      <p v-else-if="explorer.listing && !explorer.rows.length">No paper matches.</p>
      <p v-else-if="explorer.listing" class="text-muted-foreground text-xs">{{ count }}</p>
    </div>
    <ResultCards />
  </div>
  <SplitPane v-else :labels="['Table', 'Details']">
    <template #first>
      <div class="flex h-full min-h-0 flex-col">
        <ExplorerSearch :query="!ledger" />
        <div v-if="author" class="flex shrink-0 flex-wrap items-center gap-2 pb-2">
          <p data-author-heading>{{ author }}<template v-if="explorer.listing"> · Author · {{ explorer.rows.length }} paper{{ explorer.rows.length === 1 ? "" : "s" }} in the corpus</template></p>
          <Button variant="outline" size="sm" :disabled="!explorer.rows.length" @click="askAboutAuthor">Ask agent about this author</Button>
        </div>
        <div role="status" class="shrink-0">
          <p v-if="explorer.state === 'loading' && !explorer.rows.length">Finding papers…</p>
          <p v-else-if="explorer.state === 'error'">{{ explorer.problem }}</p>
          <p v-else-if="explorer.state === 'offline'">{{ OFFLINE }}</p>
          <p v-else-if="explorer.listing?.absent" class="whitespace-pre-line">{{ explorer.listing.absent }}</p>
          <p v-else-if="explorer.listing && !explorer.rows.length">No paper matches.</p>
          <p v-else-if="explorer.listing" data-count class="text-muted-foreground text-xs">{{ count }}</p>
        </div>
        <Button v-if="explorer.state === 'error' || explorer.state === 'offline'" variant="outline" size="sm" class="mt-2 self-start" @click="explorer.retry()">Try again</Button>
        <ResultsTable v-if="explorer.rows.length" />
      </div>
    </template>
    <template #second>
      <section aria-label="Details" data-details class="min-h-0 overflow-y-auto"><DetailPane /></section>
    </template>
  </SplitPane>
</template>
