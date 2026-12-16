<script setup lang="ts">
import type { UncitedRow } from "./context";

defineProps<{ row: UncitedRow }>();
const SAYS = { bare: "bare", "in-block": "in a citing block", accepted: "accepted" };
</script>

<template>
  <span class="truncate font-semibold">{{ row.card.sentence }}</span>
  <span :class="['ms-auto shrink-0 rounded px-1 font-medium', row.state === 'accepted' ? 'bg-muted text-muted-foreground' : 'bg-uncited text-uncited-foreground']">{{ SAYS[row.state] }}</span>
</template>
