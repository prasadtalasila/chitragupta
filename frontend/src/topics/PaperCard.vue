<script setup lang="ts">
import { computed } from "vue";
import { RouterLink } from "vue-router";

import { useTopicsStore } from "@/stores/topics";
import { paperLink } from "@/usage/links";

import EntryText from "./EntryText.vue";

const topics = useTopicsStore();
const view = computed(() => topics.paper.value!);
// Named a bridge by the compare route over the opened topics, never by counting here.
const bridge = computed(() => topics.bridges.value?.bridges.find((paper) => paper.citekey === view.value.citekey) ?? null);
</script>

<template>
  <section aria-labelledby="topic-paper" data-paper-card class="flex flex-col gap-2 text-xs">
    <h3 id="topic-paper" class="font-mono text-sm font-semibold">{{ view.citekey }}</h3>
    <EntryText :entry="view.entry" />
    <RouterLink :to="paperLink(view.citekey)" class="self-start underline underline-offset-4">Open in the reader</RouterLink>
    <p v-if="bridge" data-bridge class="rounded-md border p-2">This paper bridges {{ bridge.topics.join(" and ") }}: it is a member of each.</p>
    <h4 class="font-semibold">Its topics</h4>
    <ul class="flex flex-col gap-1">
      <li v-for="topic in view.topics" :key="topic.label">
        <button type="button" class="underline-offset-4 hover:underline" @click="topics.select(topic.label)">{{ topic.label }}</button>
        <span class="text-muted-foreground"> ({{ topic.score.toFixed(2) }})</span>
      </li>
    </ul>
  </section>
</template>
