<script setup lang="ts">
import { defineAsyncComponent, inject } from "vue";

import { keyOf, SOURCES } from "./context";

// Loaded on the first See source: the paper reader stays out of the draft workspace's own chunk. Drawn beside the
// card panel, never in it, so hiding the cards leaves an open overlay alone.
const SourceOverlay = defineAsyncComponent(() => import("@/paper/SourceOverlay.vue"));
const sources = inject(SOURCES)!;
</script>

<template>
  <SourceOverlay
    v-if="sources.seeing?.by === sources.view"
    :key="`${keyOf(sources.seeing.card)}:${sources.seeing.other}`"
    :card="sources.seeing.card"
    :other="sources.seeing.other"
    @close="sources.seeing = null"
  />
</template>
