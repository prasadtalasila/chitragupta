<script setup lang="ts">
import { ArrowLeft, ChevronLeft, ChevronRight, Maximize2, PanelLeftOpen } from "lucide-vue-next";
import { computed, defineAsyncComponent, provide, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useQueryMarks } from "@/composables/useQueryMarks";
import { useWayBack } from "@/composables/useWayBack";
import { parseQuery, readerQuery } from "@/explorer/query";
import { readItem, storageOf, writeItem } from "@/lib/storage";
import DraftChooser from "@/outline/DraftChooser.vue";
import OutlinePane from "@/outline/OutlinePane.vue";
import SplitPane from "@/outline/SplitPane.vue";
import { OUTLINE, useOutline } from "@/outline/useOutline";
import ReaderList from "@/explorer/ReaderList.vue";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import PaneCollapse from "@/shell/PaneCollapse.vue";
import { useExplorerStore } from "@/stores/explorer";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";
import { useHoldWatch } from "@/workspace/hold";
import { LAST_DRAFT_KEY } from "@/workspace/modes";

// Loaded with this screen's first visit, with its windowed list.
const PaperReader = defineAsyncComponent(() => import("@/paper/PaperReader.vue"));
const PaperUsage = defineAsyncComponent(() => import("@/paper/PaperUsage.vue"));
const second = ref<"outline" | "usage">("outline");

const route = useRoute();
const router = useRouter();
const explorer = useExplorerStore();
const layout = useLayoutStore();
const shell = useShellStore();
const wayBack = useWayBack();
useQueryMarks();
const citekey = computed(() => String(route.params.citekey));
const text = ref(explorer.query.q);
const results = computed(() => `Results ${explorer.rows.length}`);

watch(() => route.query, (query) => explorer.show(parseQuery(query)), { immediate: true });
watch(() => explorer.query.q, (q) => (text.value = q));

const local = storageOf(window, "localStorage");
const draft = ref<string | null>(readItem(local, LAST_DRAFT_KEY));
const outline = useOutline(draft);
useHoldWatch(() => draft.value);
provide(OUTLINE, outline);
watch(draft, (found) => found && writeItem(local, LAST_DRAFT_KEY, found));

const openIndex = computed(() => explorer.rows.findIndex((row) => row.citekey === citekey.value));

// Prev and Next at 900-1199px, where the list is in a sheet: the neighbour opens by replace, as a move does.
function neighbour(by: 1 | -1): void {
  const next = explorer.rows[openIndex.value + by];
  if (next === undefined) return;
  void router.replace({ name: "paper", params: { citekey: next.citekey }, query: readerQuery({ ...explorer.query, sel: next.citekey }, route.query) });
}

// Editing the list's search refetches and stays in R1, with the open paper still open.
function typed(value: string): void {
  text.value = value;
  const query = readerQuery({ ...explorer.query, q: value, sort: value.trim() ? "match" : "citekey", desc: false, sel: citekey.value }, route.query);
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
          <PaneCollapse pane="list" />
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
        <SplitPane :labels="['Paper', 'Outline']">
          <template #first>
            <PaperReader :citekey="citekey" :under="layout.tier === 'medium'">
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
                      <ChevronLeft aria-hidden="true" />Previous
                    </Button>
                    <Button variant="outline" size="sm" aria-label="Next paper" @click="neighbour(1)">
                      Next<ChevronRight aria-hidden="true" />
                    </Button>
                  </template>
                </div>
              </template>
              <template #end>
                <DraftChooser v-model="draft" />
              </template>
            </PaperReader>
          </template>
          <template #second="{ half }">
            <Tabs v-model="second" class="min-h-0 flex-1">
              <TabsList aria-label="Outline | Usage" class="shrink-0">
                <TabsTrigger value="outline">Outline</TabsTrigger>
                <TabsTrigger value="usage">Usage</TabsTrigger>
              </TabsList>
              <OutlinePane v-if="second === 'outline'" :outline="outline" :half="half" />
              <PaperUsage v-else :citekey="citekey" />
            </Tabs>
          </template>
        </SplitPane>
      </PaneSection>
    </template>
  </ScreenLayout>
</template>
