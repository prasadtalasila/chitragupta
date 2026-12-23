<script setup lang="ts">
import type { FeedbackRow } from "./context";

defineProps<{ row: FeedbackRow }>();
</script>

<template>
  <span class="bg-feedback text-feedback-foreground shrink-0 rounded px-1 font-medium">{{ row.comment.kind }}</span>
  <span class="truncate">{{ row.comment.text }}</span>
</template>
