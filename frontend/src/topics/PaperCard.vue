<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { usePopupPaper } from "@/panes/usePopupPaper";
import { useTopicsStore } from "@/stores/topics";

import EntryText from "./EntryText.vue";

const topics = useTopicsStore();
const { read } = usePopupPaper();
const view = computed(() => topics.paper.value!);
// Named a bridge by the compare route over the opened topics, never by counting here.
const bridge = computed(() => topics.bridges.value?.bridges.find((paper) => paper.citekey === view.value.citekey) ?? null);
</script>

<template>
  <section data-paper-card class="flex flex-col gap-2 text-xs">
    <EntryText :entry="view.entry" />
    <Button variant="outline" size="sm" class="self-start" @click="read(view.citekey)">Open paper</Button>
    <p v-if="bridge" data-bridge class="rounded-md border p-2">This paper bridges {{ bridge.topics.join(" and ") }}: it is a member of each.</p>
    <h3 class="font-semibold">Its topics</h3>
    <ul class="flex flex-col gap-1">
      <li v-for="topic in view.topics" :key="topic.label">
        <button type="button" class="underline-offset-4 hover:underline" @click="topics.select(topic.label)">{{ topic.label }}</button>
        <span class="text-muted-foreground"> ({{ topic.score.toFixed(2) }})</span>
      </li>
    </ul>
  </section>
</template>
