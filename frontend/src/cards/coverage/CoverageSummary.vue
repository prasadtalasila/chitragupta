<script setup lang="ts">
import { computed } from "vue";

import { type CoverageCardRow, where } from "./context";

const props = defineProps<{ row: CoverageCardRow }>();
const said = computed(() => {
  const { kind, candidate, rejection, card } = props.row;
  if (kind === "done") return `✓ ${where(card)} · nothing to judge`;
  if (kind === "rejected") return `${rejection!.citekey} · ${rejection!.reason} · ${rejection!.by_card ? `from this card, ${rejection!.date}` : "written while drafting"}`;
  const many = candidate!.queries.length > 1 ? ` · ${candidate!.queries.length} queries` : "";
  return `${candidate!.citekey} · rank ${candidate!.best_rank}${many}`;
});
</script>

<template>
  <span :class="['truncate', row.kind === 'done' && 'text-muted-foreground']">{{ said }}</span>
</template>
