<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { useTopicsStore } from "@/stores/topics";

const topics = useTopicsStore();
const count = computed(() => topics.graph.value!.topics.length);
// The thumb moves freely; the cut is asked for once, on release.
const held = ref(topics.settings.groups);
watch(
  () => topics.settings.groups,
  (groups) => (held.value = groups),
);
const reached = computed(() => topics.cut.value?.reached ?? null);

function moved(event: Event): void {
  held.value = Number((event.target as HTMLInputElement).value);
}
</script>

<template>
  <div class="flex items-center gap-2" data-groups>
    <label for="topic-groups" class="text-muted-foreground text-xs">Groups</label>
    <input
      id="topic-groups"
      type="range"
      min="1"
      :max="Math.max(count, held)"
      step="1"
      :value="held"
      aria-describedby="topic-groups-reached"
      class="w-28"
      @input="moved"
      @change="topics.setGroups(held)"
    >
    <output id="topic-groups-reached" for="topic-groups" class="w-24 text-xs tabular-nums">{{ held }}<template v-if="reached !== null && reached !== held"> (the tree gives {{ reached }})</template></output>
  </div>
</template>
