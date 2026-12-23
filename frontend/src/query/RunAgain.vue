<script setup lang="ts">
import { computed } from "vue";

import { dayOf } from "@/lib/day";
import type { Changes } from "@/stores/query";

import type { Paper } from "./words";

const props = defineProps<{ at: string; changes: Changes }>();

function named(papers: readonly Paper[]): string {
  return papers.map((paper) => paper.title ?? paper.citekey).join("; ");
}

const lines = computed(() => {
  const { added, gone } = props.changes;
  const found = [...(added.length ? [`New: ${named(added)}`] : []), ...(gone.length ? [`Gone: ${named(gone)}`] : [])];
  return found.length ? found : ["The same papers as before."];
});
</script>

<template>
  <div data-run-again role="status" class="bg-muted/50 flex flex-col gap-1 rounded-md px-3 py-2">
    <p>Searched again now. The saved copy of {{ dayOf(at) }} changes only when you save.</p>
    <p v-for="line in lines" :key="line">{{ line }}</p>
  </div>
</template>
