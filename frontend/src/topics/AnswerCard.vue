<script setup lang="ts">
import { computed, ref, watch } from "vue";

import type { DiscoverClusters, DiscoverPath, DiscoverWhy } from "@/api/generated/corpus/discover";
import { Button } from "@/components/ui/button";
import { OFFLINE } from "@/stores/console";
import { useTopicsStore } from "@/stores/topics";

import PathAnswer from "./PathAnswer.vue";
import { INFLATIONS, PATH_TITLES } from "./query";
import WhyAnswer from "./WhyAnswer.vue";

const topics = useTopicsStore();
// Read only once the answer is ready: the template shows the asking and the refusal before these.
const answer = computed(() => topics.answered.value!);
// Neither the grid nor why: the one view left is the path.
const path = computed(() => answer.value as DiscoverPath);
const why = computed(() => (answer.value.view === "why" ? (answer.value as DiscoverWhy) : null));
const grid = computed(() => (answer.value.view === "clusters" ? (answer.value as DiscoverClusters) : null));
const wanted = computed(() => topics.settings.answer!);
const outside = (label: string) => !topics.graph.value!.topics.some((topic) => topic.label === label);
const held = ref(topics.settings.inflation);
watch(
  () => topics.settings.inflation,
  (value) => (held.value = value),
);

function sharing(count: number): string {
  return count ? `${count} shared paper${count === 1 ? "" : "s"}` : "no shared papers at all";
}

function moved(event: Event): void {
  held.value = Number((event.target as HTMLInputElement).value);
}
</script>

<template>
  <section aria-labelledby="topic-answer" data-answer-card class="flex flex-col gap-2 text-xs">
    <template v-if="wanted === 'grid'">
      <h3 id="topic-answer" class="text-sm font-semibold">Where the families disagree</h3>
      <div class="flex items-center gap-2">
        <label for="topic-inflation" class="text-muted-foreground">Inflation</label>
        <input id="topic-inflation" type="range" :min="INFLATIONS.min" :max="INFLATIONS.max" :step="INFLATIONS.step" :value="held" class="w-28" @input="moved" @change="topics.setInflation(held)">
        <output for="topic-inflation" class="tabular-nums">{{ held.toFixed(1) }}</output>
      </div>
    </template>
    <h3 v-else-if="wanted === 'why'" id="topic-answer" class="text-sm font-semibold">Why no edge?</h3>
    <h3 v-else id="topic-answer" class="text-sm font-semibold">Path over {{ PATH_TITLES[wanted.slice(5)] }}</h3>
    <p v-if="topics.answered.state === 'loading'" role="status">Asking the core…</p>
    <template v-else-if="topics.answered.state === 'error' || topics.answered.state === 'offline'">
      <p role="status">{{ topics.answered.problem ?? OFFLINE }}</p>
      <Button size="sm" variant="outline" class="self-start" @click="topics.answered.retry()">Try again</Button>
    </template>
    <template v-else-if="grid">
      <p class="text-muted-foreground">Read from the stored MCL partitions at inflation {{ grid.inflation.toFixed(1) }}.</p>
      <h4 class="font-semibold">Talk alike, do not share papers <span class="text-muted-foreground font-normal">(one semantic cluster, different paper-sharing clusters)</span></h4>
      <ul data-semantic-only>
        <li v-for="pair in grid.semantic_only" :key="`${pair.a}|${pair.b}`">{{ pair.a }} · {{ pair.b }} <span class="text-muted-foreground">({{ sharing(pair.shared) }})</span></li>
        <li v-if="!grid.semantic_only.length" class="text-muted-foreground">None.</li>
      </ul>
      <h4 class="font-semibold">Share papers, talk differently <span class="text-muted-foreground font-normal">(one paper-sharing cluster, different semantic clusters)</span></h4>
      <ul data-overlap-only>
        <li v-for="pair in grid.overlap_only" :key="`${pair.a}|${pair.b}`">{{ pair.a }} · {{ pair.b }} <span class="text-muted-foreground">({{ sharing(pair.shared) }})</span></li>
        <li v-if="!grid.overlap_only.length" class="text-muted-foreground">None.</li>
      </ul>
      <p v-if="grid.dropped" class="text-muted-foreground">{{ grid.dropped }} more pair{{ grid.dropped === 1 ? " is" : "s are" }} not listed; the lists are capped.</p>
    </template>
    <WhyAnswer v-else-if="why" :answer="why" />
    <PathAnswer v-else :answer="path" :between="topics.settings.pins" :outside="outside" />
  </section>
</template>
