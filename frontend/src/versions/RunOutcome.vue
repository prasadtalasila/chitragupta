<script setup lang="ts">
import { ref, watch } from "vue";

const props = defineProps<{ problem: string; words: readonly string[] }>();
const root = ref<HTMLElement | null>(null);

// The page scrolls, so the words may be out of sight of the button that was pressed.
watch(
  () => [props.problem, ...props.words].join("\n"),
  () => root.value?.scrollIntoView?.({ block: "nearest" }),
  { flush: "post" },
);
</script>

<!-- The words are no live region: whoever set them has said them once. -->
<template>
  <div v-if="problem || words.length" ref="root" data-run-outcome class="flex shrink-0 flex-col gap-3">
    <div v-if="words.length" data-versions-done>
      <p v-for="line in words" :key="line">{{ line }}</p>
    </div>
    <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
  </div>
</template>
