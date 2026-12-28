<script setup lang="ts">
import { computed } from "vue";

import type { Layout } from "./axes";

const NARROW = 34;
const APART = 24;

const props = defineProps<{ layout: Layout; left: number }>();
const years = computed(() => {
  let last = -Infinity;
  return props.layout.bands.flatMap(({ year, x, width }) => {
    const middle = x + width / 2;
    if (middle - last < APART) return [];
    last = middle;
    return [{ year, middle, text: width < NARROW ? `'${String(year).slice(-2)}` : String(year) }];
  });
});
</script>

<template>
  <div data-axis-years class="bg-background sticky bottom-0 z-20 col-start-1 row-span-full row-start-1 grid self-end border-t">
    <svg :width="layout.width" height="25" class="fill-foreground col-start-1 row-start-1 text-[11px]">
      <text v-for="each in years" :key="each.year" :x="each.middle" y="17" text-anchor="middle">{{ each.text }}</text>
    </svg>
    <!-- The years scroll away under the counts. -->
    <div class="bg-background sticky left-0 col-start-1 row-start-1 justify-self-start" :style="{ width: `${left}px` }" />
  </div>
</template>
