<script setup lang="ts">
import { CURRENT, ONE_LINE, PLAIN, STALE } from "@/activity/marks";
import type { CardRow } from "@/api/profile";

defineProps<{ row: CardRow }>();
</script>

<template>
  <div class="flex flex-wrap items-center gap-1.5">
    <span data-whose :class="[row.sample ? PLAIN : CURRENT, ONE_LINE]">{{ row.sample ? "sample" : "yours" }}</span>
    <span v-if="row.problems" data-card-problems :class="[STALE, ONE_LINE]">{{ row.problems === 1 ? "1 problem" : `${row.problems} problems` }}</span>
    <span v-if="row.hides_sample" class="text-muted-foreground text-xs">hides the sample of the same name</span>
  </div>
</template>
