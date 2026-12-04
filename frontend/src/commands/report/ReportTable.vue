<script setup lang="ts">
import { useVirtualizer } from "@tanstack/vue-virtual";
import { computed, ref } from "vue";

import { type Column, VIRTUAL_PAST } from "../report";

const ROW = 32;

const props = defineProps<{ columns: Column[]; rows: string[][] }>();

const scroller = ref<HTMLElement | null>(null);
const virtual = computed(() => props.rows.length > VIRTUAL_PAST);
const grid = computed(() => ({ gridTemplateColumns: `repeat(${props.columns.length}, minmax(8rem, 1fr))` }));
const virtualizer = useVirtualizer(
  computed(() => ({
    count: virtual.value ? props.rows.length : 0,
    getScrollElement: () => scroller.value,
    estimateSize: () => ROW,
    overscan: 10,
  })),
);
const items = computed(() => virtualizer.value.getVirtualItems());
</script>

<template>
  <div v-if="virtual" ref="scroller" data-virtual tabindex="0" class="max-h-[32rem] overflow-auto rounded-md border">
    <div role="table" :aria-rowcount="rows.length + 1" class="min-w-max text-sm">
      <div role="rowgroup" class="bg-background sticky top-0 z-10 border-b">
        <div role="row" aria-rowindex="1" class="grid gap-2 px-2" :style="grid">
          <div v-for="column in columns" :key="column.key" role="columnheader" class="py-1.5 font-semibold">{{ column.label }}</div>
        </div>
      </div>
      <div role="rowgroup" class="relative" :style="{ height: `${virtualizer.getTotalSize()}px` }">
        <div
          v-for="item in items"
          :key="item.index"
          role="row"
          :aria-rowindex="item.index + 2"
          class="absolute top-0 left-0 grid w-full items-center gap-2 px-2"
          :style="{ ...grid, height: `${ROW}px`, transform: `translateY(${item.start}px)` }"
        >
          <div v-for="(cell, at) in rows[item.index]" :key="at" role="cell" class="truncate" :title="cell">{{ cell }}</div>
        </div>
      </div>
    </div>
  </div>
  <!-- Focusable, so a keyboard can scroll a table wider than its pane. -->
  <div v-else tabindex="0" class="overflow-x-auto rounded-md border">
    <table class="w-full text-sm">
      <thead class="border-b">
        <tr>
          <th v-for="column in columns" :key="column.key" scope="col" class="px-2 py-1.5 text-start font-semibold">{{ column.label }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(row, index) in rows" :key="index" class="border-b last:border-b-0">
          <td v-for="(cell, at) in row" :key="at" class="px-2 py-1 align-top break-words">{{ cell }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
