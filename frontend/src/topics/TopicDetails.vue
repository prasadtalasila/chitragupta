<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { OFFLINE } from "@/stores/console";
import { useTopicsStore } from "@/stores/topics";

import AnswerCard from "./AnswerCard.vue";
import PaperCard from "./PaperCard.vue";
import PaperLink from "./PaperLink.vue";
import TopicCard from "./TopicCard.vue";

// `graph`: whether the graph is behind, which draws the groups while nothing is pinned.
defineProps<{ graph?: boolean }>();
const topics = useTopicsStore();
const group = computed(() => topics.chosenGroup!);
const asked = computed(() => (topics.detail === "paper" ? topics.paper : topics.topic));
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
      <Button v-if="graph && !topics.settings.pins.length" variant="outline" class="mt-2" @click="topics.toggleGroup()">{{ topics.groupOpen ? "Close group" : "Open group" }}</Button>
      <ul class="mt-2 flex flex-col gap-1">
        <li v-for="label in group.members" :key="label"><button type="button" class="hover:underline" @click="topics.select(label)">{{ label }}</button></li>
      </ul>
    </section>
    <p v-else-if="asked.state === 'loading'" role="status">Reading {{ topics.settings.paper ?? topics.settings.sel }}…</p>
    <div v-else-if="!asked.value" class="flex flex-col items-start gap-2">
      <p role="status">{{ asked.problem ?? OFFLINE }}</p>
      <Button size="sm" variant="outline" @click="asked.retry()">Try again</Button>
    </div>
    <PaperCard v-else-if="topics.detail === 'paper'" />
    <TopicCard v-else />
  </div>
</template>
