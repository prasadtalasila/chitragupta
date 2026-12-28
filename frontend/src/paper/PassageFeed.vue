<script setup lang="ts">
import { defaultRangeExtractor, type Range, useVirtualizer } from "@tanstack/vue-virtual";
import { type ComponentPublicInstance, computed, nextTick, onMounted, ref } from "vue";

import type { PaperPayload } from "@/api/generated/api/paper";
import { usePaperStore } from "@/stores/paper";

import { estimate } from "./estimate";
import type { Placed } from "./figures";
import { ASK_EVENT } from "./keys";
import { nameOf } from "./labels";
import PassageBlock from "./PassageBlock.vue";
import { rowOf } from "./short";
import { keep, step } from "@/lib/roving";
import { STEP_EVENT, type StepDetail } from "@/search/focus";

export interface Marked {
  index: number;
  header: string;
  // The header names the page, not the passage, so it stands above the figures drawn before the passage.
  page?: boolean;
}

// `rows` are the passages shown, by index into the payload; every index here is a passage's, never a row's.
const props = defineProps<{ citekey: string; payload: PaperPayload; rows: readonly number[]; placed: ReadonlyMap<number, Placed>; marked?: Marked | null }>();
const emit = defineEmits<{ ask: [index: number] }>();
const paper = usePaperStore();
const scroller = ref<HTMLElement | null>(null);
const count = computed(() => props.payload.passages.length);
const selected = computed<number | null>(() => paper.selected[props.citekey] ?? null);
const active = ref(selected.value ?? 0);
const activeRow = computed(() => rowOf(props.rows, active.value));

// Before any passage is measured, so by the same first guesses the list places them by.
function startsAt(): number {
  const place = paper.place[props.citekey];
  if (!place || !props.rows.length) return paper.scrollTop[props.citekey] ?? 0;
  const guess = (index: number) => estimate(props.payload.passages[index]!, props.placed.get(index));
  const row = rowOf(props.rows, place.index);
  return props.rows.slice(0, row).reduce((sum, index) => sum + guess(index), place.part * guess(props.rows[row]!));
}
const start = startsAt();

const virtualizer = useVirtualizer(
  computed(() => {
    // Read here, so a change makes a new extractor and the list re-ranges.
    const kept = [activeRow.value, selected.value === null ? null : props.rows.indexOf(selected.value)];
    const shown = props.rows;
    const figures = props.placed;
    return {
      count: shown.length,
      getScrollElement: () => scroller.value,
      estimateSize: (row: number) => estimate(props.payload.passages[shown[row]!]!, figures.get(shown[row]!)),
      overscan: 6,
      initialOffset: start,
      rangeExtractor: (range: Range) => keep(defaultRangeExtractor(range), kept, shown.length),
      indexAttribute: "data-row",
    };
  }),
);
const items = computed(() => virtualizer.value.getVirtualItems().map((item) => ({ ...item, passage: props.rows[item.index]! })));

function measure(found: Element | ComponentPublicInstance | null): void {
  const element = found && "$el" in found ? (found.$el as Element) : found;
  if (element) virtualizer.value.measureElement(element);
}

function scrolled(event: Event): void {
  const top = (event.target as HTMLElement).scrollTop;
  const item = virtualizer.value.getVirtualItemForOffset(top);
  paper.remember(props.citekey, top, item?.size ? { index: props.rows[item.index]!, part: (top - item.start) / item.size } : undefined);
}

async function focusPassage(index: number): Promise<void> {
  active.value = index;
  virtualizer.value.scrollToIndex(rowOf(props.rows, index));
  await nextTick();
  scroller.value?.querySelector<HTMLElement>(`[data-index="${index}"]`)?.focus({ preventScroll: true });
}

function scrollToPassage(index: number, align: "auto" | "start" = "auto"): void {
  virtualizer.value.scrollToIndex(rowOf(props.rows, index), { align });
}

// A search match in a passage: from the search box the passage scrolls into view, from inside the pane it takes
// focus. A match in a hidden passage shows it.
async function onStep(event: Event): Promise<void> {
  const { index, focus } = (event as CustomEvent<StepDetail>).detail;
  paper.reveal(props.citekey, index);
  await nextTick();
  if (focus) await focusPassage(index);
  else scrollToPassage(index);
}

function choose(index: number): void {
  active.value = index;
  paper.select(props.citekey, index);
}

function onKey(event: KeyboardEvent): void {
  const onPassage = (event.target as Element).matches("[data-passage]");
  if (!onPassage || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
  const row = event.key === "Enter" ? activeRow.value : step(event.key, activeRow.value, props.rows.length);
  if (row === null) return;
  const next = props.rows[row]!;
  event.preventDefault();
  if (event.key === "Enter") choose(next);
  else void focusPassage(next);
}

// Everything that takes focus or is asked about in the feed is inside a passage.
function indexOf(event: Event): number {
  return Number((event.target as Element).closest("[data-index]")!.getAttribute("data-index"));
}

function onFocus(event: FocusEvent): void {
  active.value = indexOf(event);
}

function ask(index: number): void {
  choose(index);
  emit("ask", index);
}

function onAsk(event: Event): void {
  ask(indexOf(event));
}

// A click that ends a text selection keeps the selected passage, so text can still be copied.
function onClick(index: number): void {
  if (window.getSelection()?.isCollapsed === false) return;
  choose(index);
}

onMounted(() => (scroller.value!.scrollTop = start));

defineExpose({ focusPassage, scrollToPassage });
</script>

<template>
  <div
    ref="scroller"
    class="min-h-40 flex-1 overflow-y-auto"
    @scroll.passive="scrolled"
  >
    <div
      role="feed"
      :aria-label="`Passages of ${payload.citekey}`"
      class="relative w-full"
      :style="{ height: `${virtualizer.getTotalSize()}px` }"
      @keydown="onKey"
      @focusin="onFocus"
      @[ASK_EVENT]="onAsk"
      @[STEP_EVENT]="onStep"
    >
      <PassageBlock
        v-for="row in items"
        :key="row.passage"
        :ref="measure"
        :data-row="row.index"
        :data-index="row.passage"
        :index="row.passage"
        :citekey="citekey"
        :passage="payload.passages[row.passage]!"
        :name="nameOf(payload.passages[row.passage]!, row.passage, count, payload.source)"
        :placed="placed.get(row.passage)"
        :whole="payload.source === 'pages'"
        :selected="row.passage === selected"
        :header="row.passage === marked?.index ? marked.header : undefined"
        :page="marked?.page"
        :tabindex="row.index === activeRow ? 0 : -1"
        :aria-posinset="row.passage + 1"
        :aria-setsize="count"
        class="absolute top-0 left-0 w-full"
        :style="{ transform: `translateY(${row.start}px)` }"
        @click="onClick(row.passage)"
        @ask="ask(row.passage)"
      />
    </div>
  </div>
</template>
