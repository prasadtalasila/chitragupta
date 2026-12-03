<script setup lang="ts">
import { defaultRangeExtractor, type Range, useVirtualizer } from "@tanstack/vue-virtual";
import { type ComponentPublicInstance, computed, nextTick, onMounted, ref } from "vue";

import type { PaperPayload } from "@/api/generated/api/paper";
import { usePaperStore } from "@/stores/paper";

import { estimate } from "./estimate";
import { ASK_EVENT } from "./keys";
import { nameOf } from "./labels";
import PassageBlock from "./PassageBlock.vue";
import { keep, step } from "@/lib/roving";
import { STEP_EVENT, type StepDetail } from "@/search/focus";

const props = defineProps<{ citekey: string; payload: PaperPayload }>();
const emit = defineEmits<{ ask: [index: number] }>();
const paper = usePaperStore();
const scroller = ref<HTMLElement | null>(null);
const count = computed(() => props.payload.passages.length);
const selected = computed<number | null>(() => paper.selected[props.citekey] ?? null);
const active = ref(selected.value ?? 0);

const virtualizer = useVirtualizer(
  computed(() => {
    // Read here, so a change makes a new extractor and the list re-ranges.
    const kept = [active.value, selected.value];
    return {
      count: count.value,
      getScrollElement: () => scroller.value,
      estimateSize: (index: number) => estimate(props.payload.passages[index]!),
      overscan: 6,
      initialOffset: () => paper.scrollTop[props.citekey] ?? 0,
      rangeExtractor: (range: Range) => keep(defaultRangeExtractor(range), kept, count.value),
    };
  }),
);
const rows = computed(() => virtualizer.value.getVirtualItems());

function measure(found: Element | ComponentPublicInstance | null): void {
  const element = found && "$el" in found ? (found.$el as Element) : found;
  if (element) virtualizer.value.measureElement(element);
}

async function focusPassage(index: number): Promise<void> {
  active.value = index;
  virtualizer.value.scrollToIndex(index);
  await nextTick();
  scroller.value?.querySelector<HTMLElement>(`[data-index="${index}"]`)?.focus({ preventScroll: true });
}

function scrollToPassage(index: number): void {
  virtualizer.value.scrollToIndex(index);
}

// A search match in a passage: from the search box the passage scrolls into view, from inside the pane it takes focus.
function onStep(event: Event): void {
  const { index, focus } = (event as CustomEvent<StepDetail>).detail;
  if (focus) void focusPassage(index);
  else scrollToPassage(index);
}

function choose(index: number): void {
  active.value = index;
  paper.select(props.citekey, index);
}

function onKey(event: KeyboardEvent): void {
  const onPassage = (event.target as Element).matches("[data-passage]");
  if (!onPassage || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
  const next = event.key === "Enter" ? active.value : step(event.key, active.value, count.value);
  if (next === null) return;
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

onMounted(() => (scroller.value!.scrollTop = paper.scrollTop[props.citekey] ?? 0));

defineExpose({ focusPassage, scrollToPassage });
</script>

<template>
  <div
    ref="scroller"
    class="min-h-0 flex-1 overflow-y-auto"
    @scroll.passive="paper.remember(citekey, ($event.target as HTMLElement).scrollTop)"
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
        v-for="row in rows"
        :key="row.index"
        :ref="measure"
        :data-index="row.index"
        :index="row.index"
        :passage="payload.passages[row.index]!"
        :name="nameOf(payload.passages[row.index]!, row.index, count, payload.source)"
        :whole="payload.source === 'pages'"
        :selected="row.index === selected"
        :tabindex="row.index === active ? 0 : -1"
        :aria-posinset="row.index + 1"
        :aria-setsize="count"
        class="absolute top-0 left-0 w-full"
        :style="{ transform: `translateY(${row.start}px)` }"
        @click="onClick(row.index)"
        @ask="ask(row.index)"
      />
    </div>
  </div>
</template>
