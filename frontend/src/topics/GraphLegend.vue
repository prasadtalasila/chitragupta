<script setup lang="ts">
import { computed } from "vue";

import { useTopicsStore } from "@/stores/topics";

import { SWATCH } from "./origins";
import { ORIGINS } from "./query";

const topics = useTopicsStore();
// Only what can be drawn: the kinds of topic around the choice, or in the groups, and the links the filter keeps.
const origins = computed(() => {
  const labels = topics.settings.grouped ? null : new Set(topics.around.value?.topics.map((one) => one.label));
  const drawn = topics.whole.value!.topics.filter((topic) => labels === null || labels.has(topic.label));
  return ORIGINS.filter((origin) => drawn.some((topic) => topic.origin === origin));
});
</script>

<template>
  <ul aria-label="Legend" class="text-muted-foreground flex shrink-0 flex-wrap items-center gap-x-3 gap-y-1 pt-2 text-xs">
    <li v-if="!topics.settings.grouped" class="flex items-center gap-1"><span class="border-foreground size-3 rounded-full border-2" aria-hidden="true" />a topic you chose</li>
    <li v-for="origin in origins" :key="origin" class="flex items-center gap-1"><span :class="['size-2 rounded-full', SWATCH[origin]]" aria-hidden="true" />{{ origin }}</li>
    <li v-if="topics.settings.families.includes('overlap')" class="flex items-center gap-1"><span class="border-muted-foreground w-5 border-t" aria-hidden="true" />shares papers</li>
    <li v-if="topics.settings.families.includes('semantic')" class="flex items-center gap-1"><span class="border-muted-foreground w-5 border-t border-dashed" aria-hidden="true" />semantically near</li>
    <li>bigger = more papers</li>
  </ul>
</template>
