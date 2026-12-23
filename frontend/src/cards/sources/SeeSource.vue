<script setup lang="ts">
import { defineAsyncComponent, inject } from "vue";

import { keyOf, SOURCES } from "./context";

// Loaded on the first See source: the paper reader stays out of the draft workspace's own chunk. Drawn beside the
// card panel, never in it, so hiding the cards leaves an open overlay alone.
const SourceOverlay = defineAsyncComponent(() => import("@/paper/SourceOverlay.vue"));
const PaperOverlay = defineAsyncComponent(() => import("@/paper/PaperOverlay.vue"));
const sources = inject(SOURCES)!;

function accept(): void {
  const { card } = sources.seeing!;
  sources.seeing = null;
  void sources.accept(card);
}

function rephrase(): void {
  const { card } = sources.seeing!;
  sources.seeing = null;
  sources.rephrase(card);
}
</script>

<template>
  <SourceOverlay
    v-if="sources.seeing?.by === sources.view"
    :key="`${keyOf(sources.seeing.card)}:${sources.seeing.other}`"
    :card="sources.seeing.card"
    :other="sources.seeing.other"
    :busy="sources.busy"
    @close="sources.seeing = null"
    @accept="accept"
    @rephrase="rephrase"
  />
  <PaperOverlay
    v-if="sources.bare?.by === sources.view"
    :key="sources.bare.citekey"
    :citekey="sources.bare.citekey"
    :passage="null"
    description="Opened from its citekey in the draft"
    marker=""
    :reason="sources.bare.reason"
    @close="sources.bare = null"
  />
</template>
