<script setup lang="ts">
import type { DiscoverWhy } from "@/api/generated/corpus/discover";

defineProps<{ answer: DiscoverWhy }>();
</script>

<template>
  <p class="text-muted-foreground">{{ answer.a }} · {{ answer.b }}</p>
  <p data-says class="rounded-md border p-2 text-sm">{{ answer.says }}</p>
  <p class="text-muted-foreground">Read from the stored topic graph ({{ answer.verdict }}), corpus-wide whatever the filters.</p>
</template>
