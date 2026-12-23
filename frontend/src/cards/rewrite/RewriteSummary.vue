<script setup lang="ts">
import { computed } from "vue";

import type { RewriteRow } from "./context";
import { shortOf, wordsOf } from "./held";

const props = defineProps<{ row: RewriteRow }>();
const says = computed(() => {
  const { thread } = props.row;
  return thread.state === "writing" && !thread.accepted ? "The agent is writing…" : (wordsOf(thread) ?? thread.rounds.at(-1)!.why ?? "Ended");
});
</script>

<template>
  <span data-action class="bg-rewrite text-rewrite-foreground max-w-[60%] shrink-0 truncate rounded px-1 font-medium">{{ shortOf(row.thread.label) }}</span>
  <span class="truncate">{{ says }}</span>
</template>
