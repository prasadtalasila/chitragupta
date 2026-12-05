<script setup lang="ts">
import { computed, watch } from "vue";
import { RouterLink, useRoute } from "vue-router";

import { Button } from "@/components/ui/button";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { countLine } from "@/explorer/columns";
import DetailPane from "@/explorer/DetailPane.vue";
import ExplorerSearch from "@/explorer/ExplorerSearch.vue";
import { parseQuery } from "@/explorer/query";
import ResultCards from "@/explorer/ResultCards.vue";
import ResultsTable from "@/explorer/ResultsTable.vue";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import { useExplorerStore } from "@/stores/explorer";
import { useStatusStore } from "@/stores/status";

const OFFLINE = "The corpus cannot load while the server is not answering.";

const route = useRoute();
const explorer = useExplorerStore();
const status = useStatusStore();
const fill = useFillPrompt();
const author = computed(() => explorer.query.author);
const detailShown = computed(() => route.query.view === "detail" && explorer.selected !== null);
const count = computed(() => countLine(explorer.rows.length, status.summary?.total ?? null, explorer.query.sort));

watch(
  () => route.query,
  (query) => explorer.show(parseQuery(query)),
  { immediate: true },
);

function askAboutAuthor(): void {
  const keys = explorer.rows.map((row) => `- ${row.citekey}`).join("\n");
  void fill(`Papers by ${author.value} in the corpus:\n\n${keys}\n\n`, "Author's papers added to the prompt");
}
</script>

<template>
  <ScreenLayout screen="explorer" side-title="Details">
    <template #flex>
      <PaneSection pane="table" title="Corpus" lead>
        <template #end><RouterLink to="/topics" data-topics-link class="ms-auto text-sm underline underline-offset-4">Topics</RouterLink></template>
        <div class="flex h-full min-h-0 flex-col">
          <ExplorerSearch />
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
      </PaneSection>
    </template>
    <template #side>
      <PaneSection pane="detail" title="Details"><DetailPane /></PaneSection>
    </template>
    <template #narrow>
      <PaneSection v-if="detailShown" pane="detail" title="Details" lead><DetailPane back /></PaneSection>
      <PaneSection v-else pane="table" title="Corpus" lead>
        <ExplorerSearch />
        <div role="status" class="pb-2">
          <p v-if="explorer.state === 'loading' && !explorer.rows.length">Finding papers…</p>
          <p v-else-if="explorer.state === 'error'">{{ explorer.problem }}</p>
          <p v-else-if="explorer.state === 'offline'">{{ OFFLINE }}</p>
          <p v-else-if="explorer.listing && !explorer.rows.length">No paper matches.</p>
          <p v-else-if="explorer.listing" class="text-muted-foreground text-xs">{{ count }}</p>
        </div>
        <ResultCards />
      </PaneSection>
    </template>
  </ScreenLayout>
</template>
