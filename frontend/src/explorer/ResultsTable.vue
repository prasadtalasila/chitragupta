<script setup lang="ts">
import { defaultRangeExtractor, type Range, useVirtualizer } from "@tanstack/vue-virtual";
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { useExplorer } from "@/composables/useExplorer";
import { keep, step } from "@/lib/roving";

import { ariaSort, type Column, COLUMNS, nextSort } from "./columns";

const ROW = 36;
// One set of tracks for each width `COLUMNS` adds a column at.
const GRID = [
  "grid gap-2 px-2 grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]",
  "@[32rem]:grid-cols-[minmax(10rem,1.2fr)_minmax(12rem,2fr)_minmax(8rem,1.2fr)]",
  "@[37rem]:grid-cols-[minmax(10rem,1.2fr)_minmax(12rem,2fr)_minmax(8rem,1.2fr)_4rem]",
  "@[44rem]:grid-cols-[minmax(10rem,1.2fr)_minmax(12rem,2fr)_minmax(8rem,1.2fr)_4rem_7rem]",
].join(" ");

const { explorer, change, open, pageOf } = useExplorer();
const router = useRouter();
const scroller = ref<HTMLElement | null>(null);
const grid = ref<HTMLElement | null>(null);
const rows = computed(() => explorer.rows);
const selIndex = computed(() => rows.value.findIndex((row) => row.citekey === explorer.query.sel));

const virtualizer = useVirtualizer(
  computed(() => {
    // Read here, so a new selection makes a new extractor: aria-activedescendant must never name a removed row.
    const kept = [selIndex.value];
    return {
      count: rows.value.length,
      getScrollElement: () => scroller.value,
      estimateSize: () => ROW,
      overscan: 10,
      initialOffset: () => explorer.scrollTop[explorer.key] ?? 0,
      rangeExtractor: (range: Range) => keep(defaultRangeExtractor(range), kept, rows.value.length),
    };
  }),
);
const items = computed(() => virtualizer.value.getVirtualItems());

function rowId(index: number): string {
  return `result-row-${index}`;
}

function select(index: number): void {
  void change({ sel: rows.value[index]!.citekey });
  virtualizer.value.scrollToIndex(index);
}

// The grid, never a row or its link, has the focus, so the popup gives it back to the grid and the arrows go on.
function takeFocus(): void {
  grid.value!.focus({ preventScroll: true });
}

function show(index: number, over: "details" | "paper"): void {
  takeFocus();
  void open(rows.value[index]!.citekey, over);
}

// With a key held the browser follows the link to the paper's own page.
function followed(event: MouseEvent, index: number): void {
  if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  show(index, "paper");
}

function onKey(event: KeyboardEvent): void {
  if (event.target !== grid.value || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
  const at = selIndex.value;
  if (event.key === "Enter") {
    if (at < 0) return;
    event.preventDefault();
    show(at, "details");
    return;
  }
  // With no selection the index is -1, so the first arrow selects the first row.
  const next = step(event.key, at, rows.value.length);
  if (next === null) return;
  event.preventDefault();
  select(next);
}

function sortBy(column: Column): void {
  void change(nextSort(column, explorer.query.sort, explorer.query.desc));
}

// A way back restores the saved offset, then brings the selection into view if that offset does not show it;
// with none saved (a reload, a link) the selection alone decides. The header row sits above the rows.
// A frame later, once the pane has its height; the scrolls before it are layout's, never the person's.
let restoring = true;

function scrolled(event: Event): void {
  if (!restoring) explorer.remember((event.target as HTMLElement).scrollTop);
}

function restore(): void {
  restoring = false;
  const view = scroller.value;
  if (!view) return;
  view.scrollTop = explorer.scrollTop[explorer.key] ?? 0;
  if (selIndex.value < 0) return;
  const head = (view.querySelector('[role="rowgroup"]') as HTMLElement).offsetHeight;
  const top = selIndex.value * ROW;
  if (top < view.scrollTop) view.scrollTop = top;
  else if (head + top + ROW > view.scrollTop + view.clientHeight) view.scrollTop = head + top + ROW - view.clientHeight;
}

onMounted(() => requestAnimationFrame(restore));
</script>

<template>
  <div
    ref="scroller"
    data-results-scroller
    class="@container isolate min-h-0 flex-1 overflow-auto"
    @scroll.passive="scrolled"
  >
    <div
      ref="grid"
      role="grid"
      aria-label="Papers"
      tabindex="0"
      data-results-grid
      data-view-focus
      :aria-rowcount="rows.length + 1"
      :aria-colcount="COLUMNS.length"
      :aria-activedescendant="selIndex >= 0 ? rowId(selIndex) : undefined"
      :aria-busy="explorer.state === 'loading' || undefined"
      class="group text-sm focus:outline-none"
      :class="explorer.state === 'loading' && 'opacity-60'"
      @keydown="onKey"
    >
      <div role="rowgroup" class="bg-background sticky top-0 z-10 border-b">
        <div role="row" aria-rowindex="1" :class="GRID">
          <div v-for="(column, at) in COLUMNS" :key="column.sort" role="columnheader" :aria-colindex="at + 1" :class="column.from" :aria-sort="ariaSort(column, explorer.query.sort, explorer.query.desc)">
            <button type="button" class="py-1.5 text-start font-semibold underline-offset-2 hover:underline" @click="sortBy(column)">{{ column.label }}</button>
          </div>
        </div>
      </div>
      <div role="rowgroup" class="relative" :style="{ height: `${virtualizer.getTotalSize()}px` }">
        <div
          v-for="item in items"
          :id="rowId(item.index)"
          :key="item.index"
          role="row"
          :aria-rowindex="item.index + 2"
          :aria-selected="item.index === selIndex"
          :data-citekey="rows[item.index]!.citekey"
          :class="[GRID, item.index === selIndex ? 'bg-accent outline-ring outline-2 -outline-offset-2 group-focus:outline' : 'hover:bg-muted']"
          class="absolute top-0 left-0 w-full cursor-default items-center"
          :style="{ height: `${ROW}px`, transform: `translateY(${item.start}px)` }"
          @click="show(item.index, 'details')"
        >
          <div v-for="(column, at) in COLUMNS" :key="column.sort" role="gridcell" :aria-colindex="at + 1" class="truncate" :class="column.from">
            <a
              v-if="column.sort === 'title'"
              :href="router.resolve(pageOf(rows[item.index]!.citekey)).href"
              tabindex="-1"
              class="inline-block max-w-full truncate align-top leading-9 underline-offset-4 hover:underline"
              @focus="takeFocus"
              @click.stop="followed($event, item.index)"
            >{{ column.cell(rows[item.index]!) }}</a>
            <template v-else>{{ column.cell(rows[item.index]!) }}</template>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
