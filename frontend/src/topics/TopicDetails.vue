<script setup lang="ts">
import { computed } from "vue";
import { RouterLink } from "vue-router";

import { useTopicsStore } from "@/stores/topics";

const topics = useTopicsStore();
const group = computed(() => topics.cut.value?.groups.find((one) => one.label === topics.group) ?? null);
const shown = computed(() => {
  if (topics.settings.answer === "uncovered") return "uncovered";
  if (group.value) return "group";
  return "hint";
});
</script>

<template>
  <div data-topic-details aria-live="polite" class="flex flex-col gap-3">
    <section v-if="shown === 'uncovered'" aria-labelledby="topic-uncovered">
      <h3 id="topic-uncovered" class="font-semibold">Uncovered papers</h3>
      <p class="text-muted-foreground text-xs">Papers no topic holds, named or emergent.</p>
      <ul class="mt-2 flex flex-col gap-1">
        <li v-for="citekey in topics.graph.value!.uncovered" :key="citekey"><RouterLink :to="`/paper/${citekey}`" class="font-mono text-xs underline underline-offset-4">{{ citekey }}</RouterLink></li>
      </ul>
    </section>
    <section v-else-if="shown === 'group'" aria-labelledby="topic-group">
      <h3 id="topic-group" class="font-semibold">{{ group!.label }}</h3>
      <p class="text-muted-foreground text-xs">{{ group!.members.length }} topics merge closely in the stored hierarchy. Double-click the box to open it.</p>
      <ul class="mt-2 flex flex-col gap-1">
        <li v-for="label in group!.members" :key="label"><button type="button" class="hover:underline" @click="topics.select(label)">{{ label }}</button></li>
      </ul>
    </section>
    <p v-else class="text-muted-foreground">Choose a topic to see its papers and links. The Groups cut is the stored merge tree's, never recomputed here.</p>
  </div>
</template>
