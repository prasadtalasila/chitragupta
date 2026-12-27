<script setup lang="ts">
import { computed } from "vue";

import { useQueryStore } from "@/stores/query";
import { useQuerySummaryStore } from "@/stores/querySummary";

const query = useQueryStore();
const summary = useQuerySummaryStore();
const said = computed(() => `${summary.words} words`);

function moved(event: Event): void {
  summary.setWords(Number((event.target as HTMLInputElement).value));
}
</script>

<template>
  <div v-if="query.lengths" data-query-length class="flex items-center gap-2 text-xs">
    <label for="query-words" class="text-muted-foreground">Summary length</label>
    <input id="query-words" type="range" :min="query.lengths.min" :max="query.lengths.max" :step="query.lengths.step" :value="summary.words" :aria-valuetext="said" class="h-8 w-28 pointer-coarse:h-11" @input="moved">
    <output for="query-words" class="w-16 tabular-nums">{{ said }}</output>
  </div>
</template>
