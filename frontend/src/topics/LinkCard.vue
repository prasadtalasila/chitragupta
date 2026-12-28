<script setup lang="ts">
import { computed } from "vue";

import type { GraphTopic } from "@/api/generated/api/topic-graph";
import { useTopicsStore } from "@/stores/topics";

import { keywordsOf } from "./keywords";
import PapersTable from "./PapersTable.vue";

const topics = useTopicsStore();
const link = computed(() => topics.chosenLink!);
const ends = computed(() => [link.value.a, link.value.b].map((label) => topics.whole.value!.topics.find((topic) => topic.label === label)!) as [GraphTopic, GraphTopic]);
const kinds = computed(() => [link.value.overlap && "Shares papers", link.value.semantic && "Semantically near"].filter(Boolean).join(" · "));
const both = computed(() => {
  const [one, other] = ends.value;
  const held = new Set(other.members.map((member) => member.citekey));
  return one.members.filter((member) => held.has(member.citekey));
});
// The two papers that brought the topics near each other, one of each.
const closest = computed(() => {
  const titles = new Map(ends.value.flatMap((topic) => topic.members.map((member) => [member.citekey, member.title])));
  return (link.value.semantic?.bridge ?? []).map((citekey) => ({ citekey, title: titles.get(citekey) ?? "" }));
});
</script>

<template>
  <section data-link-card class="flex flex-col gap-3">
    <p class="text-muted-foreground text-xs">{{ kinds }}</p>
    <div v-for="topic in ends" :key="topic.label" class="text-sm">
      <button type="button" class="text-start underline underline-offset-4" @click="topics.select(topic.label)">{{ topic.label }}</button>
      <span class="text-muted-foreground ms-2 text-xs">{{ topic.members.length }} paper{{ topic.members.length === 1 ? "" : "s" }}</span>
      <p v-if="keywordsOf(topic)" data-keywords class="text-muted-foreground text-xs">Keywords: {{ keywordsOf(topic) }}</p>
    </div>
    <template v-if="both.length">
      <h3 class="text-sm font-semibold">{{ both.length === 1 ? "The paper" : `The ${both.length} papers` }} in both</h3>
      <PapersTable :papers="both" caption="Papers in both topics" />
    </template>
    <template v-else>
      <p class="text-sm">These topics share no paper. The closest pair:</p>
      <PapersTable :papers="closest" caption="The closest pair of papers" />
    </template>
  </section>
</template>
