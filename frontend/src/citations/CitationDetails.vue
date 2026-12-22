<script setup lang="ts">
import { OFFLINE } from "@/stores/console";
import { useCitationsStore } from "@/stores/citations";

import CitationCard from "./CitationCard.vue";

const citations = useCitationsStore();
</script>

<template>
  <div data-citation-details aria-live="polite">
    <p v-if="citations.settings.sel === null" class="text-muted-foreground">Choose a paper to see what it cites and what cites it.</p>
    <CitationCard v-else-if="citations.paper.value" :view="citations.paper.value" />
    <p v-else-if="citations.paper.state === 'error'" role="status">{{ citations.paper.problem }}</p>
    <p v-else-if="citations.paper.state === 'offline'" role="status">{{ OFFLINE }}</p>
    <p v-else role="status">Reading {{ citations.settings.sel }}…</p>
  </div>
</template>
