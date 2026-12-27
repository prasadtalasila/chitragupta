<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute } from "vue-router";

import { Button } from "@/components/ui/button";
import { useExplorer } from "@/composables/useExplorer";
import { useFillPrompt } from "@/composables/useFillPrompt";
import { countLine } from "@/explorer/columns";
import DetailPane from "@/explorer/DetailPane.vue";
import ExplorerSearch from "@/explorer/ExplorerSearch.vue";
import { parseQuery } from "@/explorer/query";
import ResultCards from "@/explorer/ResultCards.vue";
import ResultsTable from "@/explorer/ResultsTable.vue";
import DetailPopup from "@/panes/DetailPopup.vue";
import PopupPaper from "@/panes/PopupPaper.vue";
import { usePopupPaper } from "@/panes/usePopupPaper";
import { useLayoutStore } from "@/stores/layout";
import { useStatusStore } from "@/stores/status";

const OFFLINE = "The corpus cannot load while the server is not answering.";
const MISSING = "This paper is not in this list.";

// `ledger`: every paper, with no query to search by.
const props = defineProps<{ ledger: boolean }>();
const route = useRoute();
const { explorer, close, pageOf } = useExplorer();
const { reading, back } = usePopupPaper();
const layout = useLayoutStore();
const status = useStatusStore();
const fill = useFillPrompt();
const author = computed(() => explorer.query.author);
const wanted = computed(() => (route.query.view === "detail" ? explorer.query.sel : null));
const shown = computed(() => (wanted.value === null ? null : explorer.selected));
// A link to a paper its list lacks opens the popup with the reason; a list read again that has lost the paper closes it.
const place = computed(() => `${explorer.key} ${wanted.value}`);
const held = ref<string | null>(null);
const missing = computed(() => wanted.value !== null && explorer.listing !== null && shown.value === null && held.value !== place.value);
const chosen = computed(() => (shown.value !== null || missing.value ? wanted.value : null));
const paper = computed(() => (chosen.value === null ? null : reading.value));
const count = computed(() => countLine(explorer.rows.length, status.summary?.total ?? null, explorer.query.sort));

watch(
  () => route.query,
  (query) => {
    const state = parseQuery(query);
    explorer.show(props.ledger ? { ...state, q: "", in: "all", sort: state.sort === "match" ? "citekey" : state.sort } : state);
  },
  { immediate: true },
);

watch(
  [place, shown, () => explorer.listing],
  () => {
    if (wanted.value === null) held.value = null;
    else if (explorer.listing === null) return;
    else if (shown.value !== null) held.value = place.value;
    else if (held.value === place.value) close();
  },
  { immediate: true },
);

function askAboutAuthor(): void {
  const keys = explorer.rows.map((row) => `- ${row.citekey}`).join("\n");
  void fill(`Papers by ${author.value} in the corpus:\n\n${keys}\n\n`, "Author's papers added to the prompt");
}
</script>

<template>
  <div class="flex h-full min-h-0 flex-col">
    <DetailPopup :open="chosen !== null" :label="paper ?? shown?.title ?? chosen ?? ''" :choice="chosen ?? ''" :reading="paper" @close="close" @back="missing ? close() : back()">
      <ExplorerSearch :query="!ledger" />
      <div v-if="author" class="flex shrink-0 flex-wrap items-center gap-2 pb-2">
        <p data-author-heading>{{ author }}<template v-if="explorer.listing"> · Author · {{ explorer.rows.length }} paper{{ explorer.rows.length === 1 ? "" : "s" }} in the corpus</template></p>
        <Button variant="outline" size="sm" :disabled="!explorer.rows.length" @click="askAboutAuthor">Ask agent about this author</Button>
      </div>
      <div role="status" class="shrink-0" :class="layout.tier === 'narrow' && 'pb-2'">
        <p v-if="explorer.state === 'loading' && !explorer.rows.length">Finding papers…</p>
        <p v-else-if="explorer.state === 'error'">{{ explorer.problem }}</p>
        <p v-else-if="explorer.state === 'offline'">{{ OFFLINE }}</p>
        <p v-else-if="explorer.listing?.absent" class="whitespace-pre-line">{{ explorer.listing.absent }}</p>
        <p v-else-if="explorer.listing && !explorer.rows.length">No paper matches.</p>
        <p v-else-if="explorer.listing" data-count class="text-muted-foreground text-xs">{{ count }}</p>
      </div>
      <Button v-if="explorer.state === 'error' || explorer.state === 'offline'" variant="outline" size="sm" class="mt-2 self-start" @click="explorer.retry()">Try again</Button>
      <ResultCards v-if="layout.tier === 'narrow'" />
      <ResultsTable v-else-if="explorer.rows.length" />
      <template #details>
        <DetailPane v-if="shown" :row="shown" />
        <p v-else role="status">{{ MISSING }}</p>
      </template>
      <template #paper><PopupPaper :citekey="paper!" :details="shown !== null" :page="pageOf(paper!)" @back="back" /></template>
    </DetailPopup>
  </div>
</template>
