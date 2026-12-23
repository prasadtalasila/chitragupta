<script setup lang="ts">
import { computed } from "vue";

import type { RewriteRow } from "./context";
import { latest } from "./held";

const props = defineProps<{ row: RewriteRow }>();
// An instruction is given in full in the thread.
const action = computed(() => (props.row.thread.label.startsWith("Own instruction,") ? "Own instruction" : props.row.thread.label));
const says = computed(() => {
  const { thread } = props.row;
  return thread.state === "writing" ? "The agent is writing…" : (latest(thread)?.words ?? thread.rounds.at(-1)!.why ?? "Ended");
});
</script>

<template>
  <span data-action class="bg-rewrite text-rewrite-foreground max-w-[60%] shrink-0 truncate rounded px-1 font-medium">{{ action }}</span>
  <span class="truncate">{{ says }}</span>
</template>
