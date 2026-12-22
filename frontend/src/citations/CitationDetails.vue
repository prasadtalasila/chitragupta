<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { GONE, useCitationsStore } from "@/stores/citations";
import { OFFLINE } from "@/stores/console";

import CitationCard from "./CitationCard.vue";

const citations = useCitationsStore();
const sel = computed(() => citations.settings.sel);
// While the next paper is read, the answer held is still the last one's.
const card = computed(() => (citations.paper.value?.paper.id === sel.value ? citations.paper.value : null));
const problem = computed(() => (citations.paper.state === "offline" ? OFFLINE : citations.paper.state === "error" ? citations.paper.problem : null));
const name = computed(() => {
  const whole = citations.whole.value;
  return (whole?.view === "network" && whole.papers.find((paper) => paper.id === sel.value)?.name) || sel.value;
});
</script>

<template>
  <div data-citation-details aria-live="polite" :aria-busy="citations.paper.state === 'loading'">
    <p v-if="sel === null" class="text-muted-foreground">Choose a paper to see what it cites and what cites it.</p>
    <CitationCard v-else-if="card" :key="card.paper.id" :view="card" />
    <div v-else-if="problem" class="flex flex-col items-start gap-2">
      <p role="status">{{ problem }}</p>
      <Button v-if="problem !== GONE" variant="outline" size="sm" @click="citations.paper.retry()">Try again</Button>
    </div>
    <p v-else role="status">Reading {{ name }}…</p>
  </div>
</template>
