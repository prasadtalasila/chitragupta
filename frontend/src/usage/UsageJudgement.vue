<script setup lang="ts">
import type { JudgementEntry } from "@/api/generated/draft/dossier/discover";

defineProps<{ judgement: JudgementEntry }>();
</script>

<template>
  <div v-if="judgement.verdict === 'rejected'" class="text-sm break-words">
    <em>Rejected for “{{ judgement.query }}”:</em> {{ judgement.reason }}
  </div>
  <div v-else class="flex flex-col gap-1 text-sm break-words">
    <p><em>Why kept:</em> {{ judgement.relevance }}</p>
    <p class="text-muted-foreground">{{ judgement.claim }}</p>
  </div>
</template>
