<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, watch } from "vue";

import { Button } from "@/components/ui/button";
import CorpusHeader from "@/corpus/CorpusHeader.vue";
import { emptyListText } from "@/corpus/labels";
import { fromLedger } from "@/corpus/rows";
import StatusFilter from "@/corpus/StatusFilter.vue";
import { useConnectionStore } from "@/stores/connection";
import { isStale, useCorpusStore } from "@/stores/corpus";

import PaneSection from "./PaneSection.vue";

// Loaded once there is a list to show, with the windowed list and the combobox: the 150 KB budget.
const CollectionFilter = defineAsyncComponent(() => import("@/corpus/CollectionFilter.vue"));
const CorpusList = defineAsyncComponent(() => import("@/corpus/CorpusList.vue"));

const SYNC = "python -m chitragupta.corpus sync";

const corpus = useCorpusStore();
const connection = useConnectionStore();
const view = computed(() => corpus.view);
const stale = computed(() => isStale(corpus, connection.link));
const rows = computed(() => corpus.rows.map(fromLedger));
const filtering = computed(() => view.value === "ready" || view.value === "empty_list");

async function load(): Promise<void> {
  await corpus.load();
  if (corpus.loaded) await corpus.loadCollections();
}

onMounted(() => {
  if (corpus.state === "idle") void load();
});
// No timer of its own: a list that could not load is asked for again when the server answers.
watch(
  () => connection.link,
  (link) => {
    if (link === "connected" && corpus.state === "offline") void load();
  },
);
</script>

<template>
  <PaneSection pane="corpus" title="Corpus">
    <template #end><CorpusHeader /></template>
    <div class="flex h-full min-h-0 flex-col" :aria-busy="view === 'loading' || undefined">
      <div v-if="filtering" class="mb-2 flex shrink-0 flex-wrap items-center gap-2">
        <StatusFilter />
        <CollectionFilter />
      </div>
      <div role="status" class="shrink-0 whitespace-pre-line">
        <p v-if="stale" class="mb-2 rounded-md border p-2">
          The server is not answering; this list was loaded earlier.
        </p>
        <p v-if="view === 'loading'">Loading the corpus…</p>
        <p v-else-if="view === 'no_ledger'">{{ corpus.absent }}</p>
        <template v-else-if="view === 'empty_ledger'">
          <p>The ledger has no papers yet.</p>
          <p class="text-muted-foreground">Run <code>{{ SYNC }}</code> to populate it from your bib file.</p>
        </template>
        <p v-else-if="view === 'empty_list'">{{ emptyListText(corpus) }}</p>
        <p v-else-if="view === 'error'">{{ corpus.problem }}</p>
        <p v-else-if="view === 'offline'">The corpus cannot load while the server is not answering.</p>
      </div>
      <Button
        v-if="view === 'error' || view === 'offline'"
        variant="outline"
        size="sm"
        class="mt-2 self-start"
        @click="load"
      >
        Try again
      </Button>
      <Button v-if="view === 'empty_list'" variant="outline" size="sm" class="mt-2 self-start" @click="corpus.clearFilters()">
        Clear filters
      </Button>
      <CorpusList v-if="view === 'ready'" :rows="rows" />
    </div>
  </PaneSection>
</template>
