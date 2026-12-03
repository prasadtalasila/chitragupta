<script setup lang="ts">
import { ArrowLeft, ChevronLeft, ChevronRight, Maximize2, PanelLeftOpen } from "lucide-vue-next";
import { computed, defineAsyncComponent, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Button } from "@/components/ui/button";
import { useWayBack } from "@/composables/useWayBack";
import { parseQuery, toQuery } from "@/explorer/query";
import ReaderList from "@/explorer/ReaderList.vue";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import { useExplorerStore } from "@/stores/explorer";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

// Loaded with this screen's first visit, with its windowed list, as the workspace's Paper pane loads it.
const PaperReader = defineAsyncComponent(() => import("@/paper/PaperReader.vue"));

const route = useRoute();
const router = useRouter();
const explorer = useExplorerStore();
const layout = useLayoutStore();
const shell = useShellStore();
const wayBack = useWayBack();
const citekey = computed(() => String(route.params.citekey));
const text = ref(explorer.query.q);
const results = computed(() => `Results ${explorer.rows.length}`);

watch(() => route.query, (query) => explorer.show(parseQuery(query)), { immediate: true });
watch(() => explorer.query.q, (q) => (text.value = q));

const openIndex = computed(() => explorer.rows.findIndex((row) => row.citekey === citekey.value));

// Prev and Next at 900-1199px, where the list is in a sheet: the neighbour opens by replace, as a move does.
function neighbour(by: 1 | -1): void {
  const next = explorer.rows[openIndex.value + by];
  if (next === undefined) return;
  void router.replace({ name: "paper", params: { citekey: next.citekey }, query: toQuery({ ...explorer.query, sel: next.citekey }) });
}

// Editing the list's search refetches and stays in R1, with the open paper still open.
function typed(value: string): void {
  text.value = value;
  const query = toQuery({ ...explorer.query, q: value, sort: value.trim() ? "match" : "citekey", desc: false, sel: citekey.value });
  void router.replace({ name: "paper", params: { citekey: citekey.value }, query });
}
</script>

<template>
  <ScreenLayout screen="reader" side-title="Results">
    <template #side>
      <PaneSection pane="list" :title="results">
        <template #end>
          <Button variant="ghost" size="sm" class="ms-auto" aria-label="Table: back to the results" @click="wayBack()">
            <Maximize2 aria-hidden="true" />Table
          </Button>
        </template>
        <input
          type="search"
          aria-label="Search the results"
          placeholder="Search the results"
          :value="text"
          class="border-input bg-background mb-2 h-8 w-full rounded-md border px-2 text-sm"
          @input="typed(($event.target as HTMLInputElement).value)"
        >
        <ReaderList />
      </PaneSection>
    </template>
    <template #flex>
      <PaneSection pane="paper" title="Paper" lead>
        <PaperReader :citekey="citekey">
          <template #start>
            <div class="flex shrink-0 flex-wrap items-center gap-1">
              <Button variant="outline" size="sm" data-results-back @click="wayBack()">
                <ArrowLeft aria-hidden="true" />Results
              </Button>
              <template v-if="layout.tier === 'medium'">
                <Button variant="outline" size="sm" @click="shell.corpusDrawerOpen = true">
                  <PanelLeftOpen aria-hidden="true" />{{ results }}
                </Button>
                <Button variant="outline" size="sm" aria-label="Previous paper" @click="neighbour(-1)">
                  <ChevronLeft aria-hidden="true" />Prev
                </Button>
                <Button variant="outline" size="sm" aria-label="Next paper" @click="neighbour(1)">
                  Next<ChevronRight aria-hidden="true" />
                </Button>
              </template>
            </div>
          </template>
        </PaperReader>
      </PaneSection>
    </template>
  </ScreenLayout>
</template>
