<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { useTopicsStore } from "@/stores/topics";

import GroupsSlider from "./GroupsSlider.vue";
import TopicPickers from "./TopicPickers.vue";
import TopicSearch from "./TopicSearch.vue";

defineProps<{ graph: boolean }>();

const topics = useTopicsStore();
const uncovered = computed(() => topics.graph.value!.uncovered.length);
</script>

<template>
  <div data-topic-toolbar class="flex shrink-0 flex-wrap items-center gap-2 pb-2">
    <TopicSearch :suggest="graph" />
    <TopicPickers />
    <GroupsSlider />
    <Button variant="outline" size="sm" class="ms-auto" :aria-pressed="topics.settings.answer === 'grid'" data-ask="grid" @click="topics.ask('grid')">Disagreement grid</Button>
    <p v-if="topics.capped" role="status" class="text-muted-foreground basis-full text-xs">Papers show for three topics at a time: close one before opening another.</p>
    <Button v-if="uncovered" variant="outline" size="sm" :aria-pressed="topics.settings.answer === 'uncovered'" data-ask="uncovered" @click="topics.ask('uncovered')">Uncovered · {{ uncovered }}</Button>
  </div>
</template>
