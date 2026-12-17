<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { ActionId } from "@/actions/actions";
import { UNAVAILABLE, WHY_ID } from "@/actions/actions";
import { gateLines } from "@/actions/lines";
import { useReads } from "@/actions/useReads";
import { gateBook } from "@/api/reads";
import BookResult from "@/book/BookResult.vue";
import BookSubway from "@/book/BookSubway.vue";
import ChaptersPanel from "@/book/ChaptersPanel.vue";
import OutlinePanel from "@/book/OutlinePanel.vue";
import { currentStage, stageRows } from "@/book/stages";
import StopPanel from "@/book/StopPanel.vue";
import SubwayDots from "@/book/SubwayDots.vue";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import PaneCollapse from "@/shell/PaneCollapse.vue";
import { useBookStore } from "@/stores/book";
import { logged } from "@/stores/console";
import { useLayoutStore } from "@/stores/layout";

const route = useRoute();
const router = useRouter();
const books = useBookStore();
const layout = useLayoutStore();
const reads = useReads();
const sheetOpen = ref(false);

const book = computed(() => String(route.params.book));
const load = computed(() => books.books[book.value]);
const pipeline = computed(() => load.value?.pipeline ?? null);
const stopId = computed(() => String(route.query.stop ?? (pipeline.value ? currentStage(pipeline.value) : "outline")));
const unitId = computed(() => (route.query.unit ? String(route.query.unit) : null));
// Read only where a pipeline is drawn.
const stage = computed(() => stageRows(pipeline.value!).find((found) => found.id === stopId.value) ?? null);
const heading = computed(() => stage.value!.label);

watch(book, (found) => void books.refresh(found), { immediate: true });
// Below 900px a choice opens its panel in a bottom sheet.
watch([stopId, unitId], () => (sheetOpen.value = layout.tier === "narrow"));

function select(id: string): void {
  void router.replace({ path: route.path, query: { ...route.query, stop: id, unit: undefined } });
}

function run(id: ActionId): void {
  if (id === "status") void books.refresh(book.value, true);
  else void reads.read(id, "Gate", async () => gateLines(await logged("draft gate", gateBook(book.value))));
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
          <BookSubway v-if="layout.tier === 'narrow'" :pipeline="pipeline" :stop="stopId" />
          <template v-else>
            <OutlinePanel v-if="stage?.id === 'outline'" :pipeline="pipeline" :book="book" />
            <ChaptersPanel v-else-if="stage?.id === 'chapters' && pipeline.units" :pipeline="pipeline" :book="book" :selected="unitId" />
            <StopPanel v-else-if="stage" :pipeline="pipeline" :stop="stage.stop" :busy="reads.busy" @run="run" />
            <BookResult v-if="reads.result.value && stopId === 'assemble'" :result="reads.result.value" />
          </template>
        </template>
        <p :id="WHY_ID" hidden>{{ UNAVAILABLE }}</p>
      </PaneSection>
    </template>
  </ScreenLayout>
  <Sheet v-if="layout.tier === 'narrow' && pipeline && stage" v-model:open="sheetOpen">
    <SheetContent side="bottom" class="max-h-[50dvh] overflow-y-auto p-4">
      <SheetTitle>{{ heading }}</SheetTitle>
      <SheetDescription class="sr-only">The {{ heading }} panel.</SheetDescription>
      <OutlinePanel v-if="stage!.id === 'outline'" :pipeline="pipeline" :book="book" />
      <ChaptersPanel v-else-if="stage!.id === 'chapters' && pipeline.units" :pipeline="pipeline" :book="book" :selected="unitId" />
      <StopPanel v-else :pipeline="pipeline" :stop="stage!.stop" :busy="reads.busy" @run="run" />
      <BookResult v-if="reads.result.value && stopId === 'assemble'" :result="reads.result.value" />
    </SheetContent>
  </Sheet>
</template>
