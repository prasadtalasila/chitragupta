<script setup lang="ts">
import { computed } from "vue";

import type { CitationsNetwork, Paper } from "@/api/generated/corpus/citations";

import { COUNTS, type Pane } from "./axes";
import type { Point } from "./corners";
import { countOf, estimateOf, yearOf } from "./elements";

const WIDTH = 300;
const NUMBERS = new Intl.NumberFormat("en");

const props = defineProps<{ network: CitationsNetwork; paper: Paper; at: Point; pane: Pane; scroller: HTMLElement }>();
const facts = computed(() => {
  const count = countOf(props.paper);
  const year = yearOf(props.network, props.paper);
  const cited = count === null ? "citations unknown" : `${NUMBERS.format(count)} citation${count === 1 ? "" : "s"}`;
  return `${estimateOf(props.network, props.paper.id) ? `about ${year}, estimated` : year} · ${cited}`;
});
// Under the paper in the upper half of what is in view, else over it.
const above = computed(() => props.at.y - props.scroller.scrollTop > props.pane.height / 2);
const place = computed(() => ({
  left: `${Math.max(COUNTS, Math.min(props.at.x + 14, props.scroller.scrollLeft + props.pane.width - WIDTH - 8))}px`,
  top: `${props.at.y + (above.value ? -12 : 12)}px`,
  width: `${WIDTH}px`,
}));
</script>

<template>
  <div data-citation-tip :class="['bg-background pointer-events-none absolute z-30 rounded-md border px-2.5 py-1.5 text-xs shadow-lg', above ? '-translate-y-full' : '']" :style="place">
    <p class="font-semibold break-words">{{ paper.name }}</p>
    <p v-if="paper.title">{{ paper.title }}</p>
    <p class="text-muted-foreground">{{ facts }}</p>
  </div>
</template>
