<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { useTopicsStore } from "@/stores/topics";

import AnswerCard from "./AnswerCard.vue";
import LinkCard from "./LinkCard.vue";
import PaperLink from "./PaperLink.vue";
import TopicCard from "./TopicCard.vue";

// `graph`: whether the graph is behind.
defineProps<{ graph?: boolean }>();
const topics = useTopicsStore();
const group = computed(() => topics.chosenGroup!);
const known = computed(() => topics.whole.value!.topics.some((topic) => topic.label === topics.settings.sel));
</script>

<template>
  <div data-topic-details class="flex flex-col gap-3">
    <section v-if="topics.detail === 'uncovered'">
      <p class="text-muted-foreground text-xs">Papers no topic holds, named or emergent.</p>
      <ul class="mt-2 flex flex-col gap-1">
        <li v-for="citekey in topics.graph.value!.uncovered" :key="citekey"><PaperLink :citekey="citekey" class="text-xs" /></li>
      </ul>
    </section>
    <AnswerCard v-else-if="topics.detail === 'answer'" />
    <section v-else-if="topics.detail === 'group'">
      <p class="text-muted-foreground text-xs">{{ group.members.length }} topics merge closely in the stored hierarchy.</p>
      <Button v-if="graph && topics.settings.grouped" variant="outline" class="mt-2" @click="topics.toggleGroup()">{{ topics.groupOpen ? "Close group" : "Open group" }}</Button>
      <ul class="mt-2 flex flex-col gap-1">
        <li v-for="label in group.members" :key="label"><button type="button" class="hover:underline" @click="topics.select(label)">{{ label }}</button></li>
      </ul>
    </section>
    <LinkCard v-else-if="topics.detail === 'link'" />
    <TopicCard v-else-if="known" :key="topics.settings.sel!" :label="topics.settings.sel!" :graph="graph" />
    <p v-else role="status">This topic is no longer in the graph.</p>
  </div>
</template>
