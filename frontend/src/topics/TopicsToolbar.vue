<script setup lang="ts">
import { computed } from "vue";

import ToggleButton from "@/components/ToggleButton.vue";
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
    <p v-if="topics.capped" role="status" class="text-muted-foreground basis-full text-xs">Papers show for three topics at a time: close one before opening another.</p>
    <ToggleButton v-if="uncovered" class="ms-auto" :pressed="topics.settings.answer === 'uncovered'" data-ask="uncovered" @click="topics.ask('uncovered')">Uncovered · {{ uncovered }}</ToggleButton>
  </div>
</template>
