<script setup lang="ts">
import { computed, defineAsyncComponent, onBeforeUnmount, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import BookSubway from "@/book/BookSubway.vue";
import ChaptersPanel from "@/book/ChaptersPanel.vue";
import OutlinePanel from "@/book/OutlinePanel.vue";
import { currentStage, stageNext, stageOfStop, stageRows } from "@/book/stages";
import StopWords from "@/book/StopWords.vue";
import SubwayDots from "@/book/SubwayDots.vue";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import PaneCollapse from "@/shell/PaneCollapse.vue";
import { useBookStore } from "@/stores/book";
import { useLayoutStore } from "@/stores/layout";

// Loaded on first visit to the stage, to keep it out of the initial JS (the 170 KB budget).
const AssemblePanel = defineAsyncComponent(() => import("@/book/AssemblePanel.vue"));
const ReadPanel = defineAsyncComponent(() => import("@/book/ReadPanel.vue"));

const route = useRoute();
const router = useRouter();
const books = useBookStore();
const layout = useLayoutStore();
const sheetOpen = ref(false);

const book = computed(() => String(route.params.book));
const load = computed(() => books.books[book.value]);
const pipeline = computed(() => load.value?.pipeline ?? null);
const stopId = computed(() => stageOfStop(String(route.query.stop ?? (pipeline.value ? currentStage(pipeline.value) : "outline"))));
const unitId = computed(() => (route.query.unit ? String(route.query.unit) : null));
// Read only where a pipeline is drawn.
const stage = computed(() => stageRows(pipeline.value!).find((found) => found.id === stopId.value) ?? null);
const heading = computed(() => stage.value!.label);

watch(book, (found) => void books.refresh(found), { immediate: true });
// No line on Assemble: a run is under way, perhaps in a terminal, which tells the page nothing when it ends.
const AGAIN = 5000;
let asking: ReturnType<typeof setTimeout> | undefined;
watch(load, (found) => {
  clearTimeout(asking);
  if (found?.pipeline && found.state !== "loading" && !stageNext(found.pipeline, "assemble")) asking = setTimeout(() => void books.refresh(book.value), AGAIN);
});
onBeforeUnmount(() => clearTimeout(asking));
// Below 900px a choice opens its panel in a bottom sheet.
watch([stopId, unitId], () => (sheetOpen.value = layout.tier === "narrow"));

function select(id: string): void {
  void router.replace({ path: route.path, query: { ...route.query, stop: id, unit: undefined } });
}
</script>

<template>
  <ScreenLayout screen="book" side-title="Book pipeline">
    <template #side>
      <PaneSection pane="subway" title="Pipeline">
        <template #end><PaneCollapse pane="subway" class="ms-auto" /></template>
        <BookSubway v-if="pipeline" :pipeline="pipeline" :stop="stopId" />
      </PaneSection>
    </template>
    <template #strip>
      <SubwayDots :pipeline="pipeline" @select="select" />
    </template>
    <template #flex>
      <PaneSection pane="stop" :title="pipeline?.title ?? book" lead>
        <div role="status" :aria-busy="load?.state === 'loading' || undefined">
          <p v-if="load?.state === 'loading' && !pipeline">Loading the book's pipeline…</p>
          <p v-else-if="load?.state === 'error'">{{ load.problem }}</p>
          <p v-else-if="load?.state === 'offline'">The server is not answering; this pipeline was loaded earlier.</p>
        </div>
        <template v-if="pipeline">
          <BookSubway v-if="layout.tier === 'narrow'" :pipeline="pipeline" :stop="stopId" @chosen="sheetOpen = true" />
          <template v-else>
            <OutlinePanel v-if="stage?.id === 'outline'" :pipeline="pipeline" :book="book" />
            <ChaptersPanel v-else-if="stage?.id === 'chapters' && pipeline.units" :pipeline="pipeline" :book="book" :selected="unitId" />
            <AssemblePanel v-else-if="stage?.id === 'assemble'" :pipeline="pipeline" :book="book" />
            <ReadPanel v-else-if="stage?.id === 'read'" :pipeline="pipeline" :book="book" :selected="unitId" />
            <StopWords v-else-if="stage" :stop="stage.stop" />
          </template>
        </template>
      </PaneSection>
    </template>
  </ScreenLayout>
  <Sheet v-if="layout.tier === 'narrow' && pipeline && stage" v-model:open="sheetOpen">
    <SheetContent side="bottom" class="max-h-[50dvh] overflow-y-auto p-4">
      <SheetTitle>{{ heading }}</SheetTitle>
      <SheetDescription class="sr-only">The {{ heading }} panel.</SheetDescription>
      <OutlinePanel v-if="stage!.id === 'outline'" :pipeline="pipeline" :book="book" />
      <ChaptersPanel v-else-if="stage!.id === 'chapters' && pipeline.units" :pipeline="pipeline" :book="book" :selected="unitId" />
      <AssemblePanel v-else-if="stage!.id === 'assemble'" :pipeline="pipeline" :book="book" />
      <ReadPanel v-else-if="stage!.id === 'read'" :pipeline="pipeline" :book="book" :selected="unitId" />
      <StopWords v-else :stop="stage!.stop" />
    </SheetContent>
  </Sheet>
</template>
