<script setup lang="ts">
import { computed } from "vue";

import { usePopupPaper } from "@/panes/usePopupPaper";
import { useTopicsStore } from "@/stores/topics";

const topics = useTopicsStore();
const { read } = usePopupPaper();
const papers = computed(() => {
  const { topic, members } = topics.topic.value!;
  const titles = new Map(topics.graph.value!.topics.find((one) => one.label === topic.label)?.members.map((member) => [member.citekey, member.title]));
  return members.map(({ citekey }) => ({ citekey, title: titles.get(citekey) }));
});
</script>

<template>
  <section id="topic-papers" aria-label="Papers">
    <ul class="flex flex-col gap-2 text-sm">
      <li v-for="paper in papers" :key="paper.citekey">
        <button type="button" :class="['block text-start underline underline-offset-4', !paper.title && 'font-mono text-xs']" @click="read(paper.citekey)">{{ paper.title || paper.citekey }}</button>
        <span v-if="paper.title" class="text-muted-foreground block font-mono text-xs break-all">{{ paper.citekey }}</span>
      </li>
    </ul>
  </section>
</template>
