<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { ActionId } from "@/actions/actions";
import { UNAVAILABLE, WHY_ID } from "@/actions/actions";
import { gateLines } from "@/actions/lines";
import ResultSheet from "@/actions/ResultSheet.vue";
import { useReads } from "@/actions/useReads";
import { authoredShown, confirmThen } from "@/authored/confirm";
import { gate, gateBook } from "@/api/reads";
import BookSubway from "@/book/BookSubway.vue";
import ChapterPanel from "@/book/ChapterPanel.vue";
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
import { useStepsStore } from "@/stores/steps";

const route = useRoute();
const router = useRouter();
const books = useBookStore();
const steps = useStepsStore();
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
const chapter = computed(() => pipeline.value?.units?.chapters.find((found) => found.id === unitId.value) ?? null);
// The chapter's first unit, the one its panel shows.
const draft = computed(() => (chapter.value ? pipeline.value!.units!.units.find((row) => row.id === chapter.value!.units[0])!.draft : null));
const heading = computed(() => (chapter.value ? chapter.value.title : stage.value!.label));

watch(book, (found) => void books.refresh(found), { immediate: true });
// Below 900px a choice opens its panel in a bottom sheet.
watch([stopId, unitId], () => (sheetOpen.value = layout.tier === "narrow"));

function select(id: string, unit?: string): void {
  void router.replace({ path: route.path, query: { ...route.query, stop: id, unit } });
}

const READS: Partial<Record<ActionId, [string, () => Promise<readonly string[]>]>> = {
  gate: ["Gate", async () => gateLines(await logged("draft gate", draft.value ? gate(draft.value) : gateBook(book.value)))],
};

// One unit per click: each record carries its own digest. The sources are ticked by the person, none by default.
async function accept() {
  const unit = chapter.value!.units[0]!;
  const result = await confirmThen("/api/draft/unit/accept", { book: book.value, unit }, { action: "Accept", choose: "sources" });
  if (result === null) return null;
  void books.refresh(book.value);
  return authoredShown(result, `Accepted ${unit} at digest ${String(result.payload.input_digest)}.`);
}

function run(id: ActionId): void {
  if (id === "accept-chapter") void reads.write(id, "Accept chapter", accept);
  else if (id === "status") {
    void books.refresh(book.value, true);
    if (draft.value) void steps.refresh(draft.value, true);
  } else {
    const [title, fetch] = READS[id]!;
    void reads.read(id, title, fetch);
  }
}
</script>

<template>
  <ScreenLayout screen="book" side-title="Book pipeline">
    <template #side>
      <PaneSection pane="subway" title="Pipeline">
        <template #end><PaneCollapse pane="subway" class="ms-auto" /></template>
        <BookSubway v-if="pipeline" :pipeline="pipeline" :stop="stopId" :unit="unitId" />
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
          <BookSubway v-if="layout.tier === 'narrow'" :pipeline="pipeline" :stop="stopId" :unit="unitId" />
          <template v-else>
            <ChapterPanel v-if="chapter" :pipeline="pipeline" :chapter="chapter" :busy="reads.busy" @run="run" />
            <OutlinePanel v-else-if="stage?.id === 'outline'" :pipeline="pipeline" :book="book" />
            <StopPanel v-else-if="stage" :pipeline="pipeline" :stop="stage.stop" :busy="reads.busy" @run="run" />
          </template>
        </template>
        <p :id="WHY_ID" hidden>{{ UNAVAILABLE }}</p>
      </PaneSection>
    </template>
  </ScreenLayout>
  <Sheet v-if="layout.tier === 'narrow' && pipeline && (chapter || stage)" v-model:open="sheetOpen">
    <SheetContent side="bottom" class="max-h-[50dvh] overflow-y-auto p-4">
      <SheetTitle>{{ heading }}</SheetTitle>
      <SheetDescription class="sr-only">The {{ heading }} panel.</SheetDescription>
      <ChapterPanel v-if="chapter" :pipeline="pipeline" :chapter="chapter" :busy="reads.busy" @run="run" />
      <OutlinePanel v-else-if="stage!.id === 'outline'" :pipeline="pipeline" :book="book" />
      <StopPanel v-else :pipeline="pipeline" :stop="stage!.stop" :busy="reads.busy" @run="run" />
    </SheetContent>
  </Sheet>
  <ResultSheet v-model:open="reads.open.value" :result="reads.result.value" />
</template>
