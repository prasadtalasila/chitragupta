<script setup lang="ts">
import { computed } from "vue";

import type { Pane } from "@/shell/panes";
import { useSearchStore } from "@/stores/search";

import { countLine } from "./words";

const props = defineProps<{ pane: Pane }>();
const search = useSearchStore();
const count = computed(() => search.counts[props.pane]);
</script>

<!-- Shown as "Paper 14", named "Paper, 14 matches". -->
<template>
  <template v-if="count !== null">
    <span aria-hidden="true" data-count-badge class="bg-muted rounded-full px-1.5 text-xs tabular-nums">{{ count }}</span>
    <span class="sr-only">, {{ countLine(pane, count) }}</span>
  </template>
</template>
