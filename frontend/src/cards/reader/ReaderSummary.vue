<script setup lang="ts">
import type { ReaderRow } from "./context";

defineProps<{ row: ReaderRow }>();
</script>

<template>
  <span class="truncate font-semibold">{{ row.finding.term ?? (row.finding.kind === 'correction' ? 'Looks wrong' : row.finding.quote) }}</span>
  <span :class="['ms-auto shrink-0 rounded px-1 font-medium', row.finding.kind === 'correction' ? 'bg-rejected text-rejected-foreground' : 'bg-reader text-reader-foreground']">{{ row.finding.kind }}</span>
</template>
