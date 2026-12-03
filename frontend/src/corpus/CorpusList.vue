<script setup lang="ts">
import { defaultRangeExtractor, type Range, useVirtualizer } from "@tanstack/vue-virtual";
import { type ComponentPublicInstance, computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { useShowPane } from "@/composables/useShowPane";
import { keep, step } from "@/lib/roving";
import { STEP_EVENT, type StepDetail } from "@/search/focus";
import { useCorpusStore } from "@/stores/corpus";
import { useLayoutStore } from "@/stores/layout";
import { useSearchStore } from "@/stores/search";
import { useShellStore } from "@/stores/shell";

import CorpusRow from "./CorpusRow.vue";
import { estimate } from "./estimate";
import type { DisplayRow } from "./rows";

// `openPaper`: where a row opens, in place of the workspace, with `openKey` the paper it shows.
const props = defineProps<{ rows: readonly DisplayRow[]; openPaper?: (citekey: string) => void; openKey?: string | null }>();
const corpus = useCorpusStore();
const layout = useLayoutStore();
const shell = useShellStore();
const search = useSearchStore();
const busy = computed(() => corpus.busy || search.busy);
const route = useRoute();
const router = useRouter();
const showPane = useShowPane();
const scroller = ref<HTMLElement | null>(null);
const count = computed(() => props.rows.length);
const openKey = computed(() => {
  if (props.openPaper) return props.openKey ?? null;
  return typeof route.params.citekey === "string" ? route.params.citekey : null;
});
const openIndex = computed(() => props.rows.findIndex((row) => row.citekey === openKey.value));

const virtualizer = useVirtualizer(
  computed(() => {
    // Read here, so a change makes a new extractor: aria-activedescendant must never name a removed row.
    const kept = [corpus.active, openIndex.value];
    return {
      count: count.value,
      getScrollElement: () => scroller.value,
      // Before the first render there is no list to measure, and two lines is the safer guess.
      estimateSize: (index: number) => estimate(props.rows[index]!, scroller.value?.clientWidth ?? 0),
      // A hit is measured apart from the ledger row at its index, so the list a search gives back keeps its sizes and
      // the virtualizer moves no scroll to make up for a row that changed height.
      getItemKey: (index: number) => (props.rows[index]!.snippet === null ? index : `hit-${index}`),
      overscan: 8,
      initialOffset: () => corpus.scrollTop,
      rangeExtractor: (range: Range) => keep(defaultRangeExtractor(range), kept, count.value),
    };
  }),
);
const items = computed(() => virtualizer.value.getVirtualItems());

function optionId(index: number): string {
  return `corpus-row-${index}`;
}

function measure(found: Element | ComponentPublicInstance | null): void {
  const element = found && "$el" in found ? (found.$el as Element) : found;
  if (element) virtualizer.value.measureElement(element);
}

function move(index: number): void {
  corpus.activate(index);
  virtualizer.value.scrollToIndex(index);
}

// Never on a move of the active row: each open asks the one core executor for up to 3 MB.
async function open(index: number): Promise<void> {
  corpus.activate(index);
  if (props.openPaper) return props.openPaper(props.rows[index]!.citekey);
  await router.push({ name: "workspace", params: { citekey: props.rows[index]!.citekey }, query: route.query });
  if (layout.tier === "wide") return;
  shell.corpusDrawerOpen = false;
  await showPane("paper");
}

// A search match: the active row moves to it, and the paper does not open.
function onStep(event: Event): void {
  move((event as CustomEvent<StepDetail>).detail.index);
}

function onKey(event: KeyboardEvent): void {
  if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
  const active = Math.min(corpus.active, count.value - 1);
  const next = event.key === "Enter" ? active : step(event.key, active, count.value);
  if (next === null) return;
  event.preventDefault();
  if (event.key === "Enter") void open(next);
  else move(next);
}

onMounted(() => (scroller.value!.scrollTop = corpus.scrollTop));
// New rows bring their own place: the top for a new list, the snapshot's for the ledger list a search gives back.
watch(
  () => props.rows,
  () => (scroller.value!.scrollTop = corpus.scrollTop),
  { flush: "post" },
);
</script>

<template>
  <div
    ref="scroller"
    class="@container min-h-0 flex-1 overflow-y-auto"
    @scroll.passive="corpus.remember(($event.target as HTMLElement).scrollTop)"
  >
    <div
      role="listbox"
      aria-label="Papers"
      tabindex="0"
      :aria-activedescendant="optionId(Math.min(corpus.active, count - 1))"
      :aria-busy="busy || undefined"
      class="group relative w-full"
      :class="busy && 'opacity-60'"
      :style="{ height: `${virtualizer.getTotalSize()}px` }"
      @keydown="onKey"
      @[STEP_EVENT]="onStep"
    >
      <CorpusRow
        v-for="item in items"
        :id="optionId(item.index)"
        :key="item.index"
        :ref="measure"
        :data-index="item.index"
        :row="rows[item.index]!"
        :active="item.index === corpus.active"
        :open="item.index === openIndex"
        :aria-posinset="item.index + 1"
        :aria-setsize="count"
        class="absolute top-0 left-0 w-full"
        :style="{ transform: `translateY(${item.start}px)` }"
        @click="open(item.index)"
      />
    </div>
  </div>
</template>
