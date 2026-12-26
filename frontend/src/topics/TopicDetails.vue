<script setup lang="ts">
import { computed } from "vue";
import { RouterLink } from "vue-router";

import { Button } from "@/components/ui/button";
import { useTopicsStore } from "@/stores/topics";
import { paperLink } from "@/usage/links";

import AnswerCard from "./AnswerCard.vue";
import PaperCard from "./PaperCard.vue";
import TopicCard from "./TopicCard.vue";

// `graph`: whether the graph is behind, which draws the groups while nothing is pinned.
defineProps<{ graph?: boolean }>();
const topics = useTopicsStore();
const group = computed(() => topics.chosenGroup!);
// The stored merge tree as written; a row naming a topic the Nodes choice hid is left out, a merge's own id kept.
const merges = computed(() => {
  const graph = topics.graph.value!;
  const shownLabels = new Set(graph.topics.map((topic) => topic.label));
  const ids = new Set(graph.hierarchy.map((merge) => merge.id));
  const drawn = (end: string) => shownLabels.has(end) || ids.has(end);
  return graph.hierarchy.filter((merge) => drawn(merge.a) && drawn(merge.b));
});
</script>

<template>
  <div data-topic-details class="flex flex-col gap-3">
    <section v-if="topics.detail === 'uncovered'">
      <p class="text-muted-foreground text-xs">Papers no topic holds, named or emergent.</p>
      <ul class="mt-2 flex flex-col gap-1">
        <li v-for="citekey in topics.graph.value!.uncovered" :key="citekey"><RouterLink :to="paperLink(citekey)" class="font-mono text-xs underline underline-offset-4">{{ citekey }}</RouterLink></li>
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
    <template v-else-if="topics.detail === 'paper'">
      <p v-if="topics.paper.state === 'loading'" role="status">Reading {{ topics.settings.paper }}…</p>
      <PaperCard v-else-if="topics.paper.value" />
      <p v-else role="status">{{ topics.paper.problem ?? "The server is not answering." }}</p>
    </template>
    <template v-else-if="topics.detail === 'topic'">
      <p v-if="topics.topic.state === 'loading'" role="status">Reading {{ topics.settings.sel }}…</p>
      <TopicCard v-else-if="topics.topic.value" />
      <p v-else role="status">{{ topics.topic.problem ?? "The server is not answering." }}</p>
    </template>
    <template v-else>
      <p class="text-muted-foreground">Choose a topic to see its papers and links. The Groups cut is the stored merge tree's, never recomputed here.</p>
      <details v-if="merges.length" data-hierarchy class="text-xs">
        <summary class="cursor-pointer font-semibold">Merge hierarchy</summary>
        <ol class="mt-1 flex flex-col gap-1">
          <li v-for="merge in merges" :key="merge.id"><span class="font-mono">{{ merge.id }}</span>: {{ merge.a }} + {{ merge.b }} <span class="text-muted-foreground">at {{ merge.distance.toFixed(2) }}</span></li>
        </ol>
      </details>
    </template>
  </div>
</template>
