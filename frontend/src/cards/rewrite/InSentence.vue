<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{ lead: string; words: string; trail: string }>();

// Words kept of the text on each side, counted with the space beside the reply.
const MOST = 13;

const before = computed(() => {
  const held = props.lead.split(" ");
  return held.length > MOST ? `… ${held.slice(-MOST).join(" ")}` : props.lead;
});
const after = computed(() => {
  const held = props.trail.split(" ");
  return held.length > MOST ? `${held.slice(0, MOST).join(" ")} …` : props.trail;
});
</script>

<template>
  <blockquote class="border-s-2 ps-2 wrap-anywhere"><span v-if="before" class="text-muted-foreground">{{ before }}</span><span data-words>{{ words }}</span><span v-if="after" class="text-muted-foreground">{{ after }}</span></blockquote>
</template>
