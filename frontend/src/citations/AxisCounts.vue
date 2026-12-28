<script setup lang="ts">
import { computed } from "vue";

import type { Layout, Step } from "./axes";

const APART = 13;

const props = defineProps<{ layout: Layout; width: number }>();
const NUMBERS = new Intl.NumberFormat("en");
// 0 and the powers of ten first, then what fits between them.
const labels = computed(() => {
  const kept: Step[] = [];
  for (const step of [...props.layout.steps].sort((a, b) => Number(b.strong) - Number(a.strong))) {
    if (kept.every((other) => Math.abs(other.y - step.y) >= APART)) kept.push(step);
  }
  return kept;
});
</script>

<template>
  <div data-axis-counts class="bg-background pointer-events-none sticky left-0 z-10 col-start-1 row-start-1 justify-self-start border-e">
    <svg :width="width - 1" :height="layout.height" class="fill-foreground block text-[11px]">
      <text v-for="each in labels" :key="each.count" :x="width - 7" :y="each.y + 4" text-anchor="end">{{ NUMBERS.format(each.count) }}</text>
    </svg>
  </div>
</template>
