<script setup lang="ts">
import { defaultRangeExtractor, type Range, useVirtualizer } from "@tanstack/vue-virtual";
import { computed, onMounted, ref } from "vue";

import { useExplorer } from "@/composables/useExplorer";
import { keep, step } from "@/lib/roving";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { ariaSort, type Column, COLUMNS, nextSort } from "./columns";

const ROW = 36;
const GRID = "grid grid-cols-[minmax(10rem,1.2fr)_minmax(12rem,2fr)_minmax(8rem,1.2fr)_4rem_7rem] gap-2 px-2";

const { explorer, change, open } = useExplorer();
const layout = useLayoutStore();
const shell = useShellStore();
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

// At 900-1199px the details are a sheet: the first Enter shows them, a second opens the paper.
function choose(index: number): void {
  if (layout.tier === "medium" && !shell.corpusDrawerOpen) {
    select(index);
    shell.corpusDrawerOpen = true;
    return;
  }
  void open(rows.value[index]!.citekey);
}

function onKey(event: KeyboardEvent): void {
  if (event.target !== grid.value || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
  const at = selIndex.value;
  if (event.key === "Enter") {
    if (at < 0) return;
    event.preventDefault();
    choose(at);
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

function clicked(index: number): void {
  if (layout.tier === "medium") shell.corpusDrawerOpen = true;
  select(index);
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
    class="min-h-0 flex-1 overflow-auto"
    @scroll.passive="scrolled"
  >
    <div
      ref="grid"
      role="grid"
      aria-label="Papers"
      tabindex="0"
      data-results-grid
      :aria-rowcount="rows.length + 1"
      :aria-colcount="COLUMNS.length"
      :aria-activedescendant="selIndex >= 0 ? rowId(selIndex) : undefined"
      :aria-busy="explorer.state === 'loading' || undefined"
      class="group min-w-[44rem] text-sm focus:outline-none"
      :class="explorer.state === 'loading' && 'opacity-60'"
      @keydown="onKey"
    >
      <div role="rowgroup" class="bg-background sticky top-0 z-10 border-b">
        <div role="row" aria-rowindex="1" :class="GRID">
          <div v-for="column in COLUMNS" :key="column.sort" role="columnheader" :aria-sort="ariaSort(column, explorer.query.sort, explorer.query.desc)">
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
          @click="clicked(item.index)"
          @dblclick="open(rows[item.index]!.citekey)"
        >
          <div v-for="column in COLUMNS" :key="column.sort" role="gridcell" class="truncate">{{ column.cell(rows[item.index]!) }}</div>
        </div>
      </div>
    </div>
  </div>
</template>
