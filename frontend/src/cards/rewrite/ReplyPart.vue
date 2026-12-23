<script setup lang="ts">
import type { Round } from "./held";

defineProps<{ reply: NonNullable<Round["reply"]> }>();
</script>

<template>
  <div>
    <p class="text-muted-foreground"><span class="font-medium">Suggested</span> · {{ reply.counts[0] }} → {{ reply.counts[1] }} words</p>
    <blockquote class="border-primary border-s-2 ps-2 wrap-anywhere">{{ reply.words }}</blockquote>
  </div>
  <div v-for="one in reply.support" :key="one.citekey" data-support class="rounded border px-2 py-1 wrap-anywhere">
    <p><span class="font-medium">Kept evidence</span> · {{ one.citekey }}<template v-if="one.kind === 'claim'"> · summary</template></p>
    {{ " " }}
    <p v-if="one.kind === 'quote'" class="italic">“{{ one.text }}”</p>
    <p v-else>{{ one.text }}</p>
  </div>
  <p v-for="warning in reply.comment.warnings" :key="warning" data-warning class="bg-accent text-foreground rounded px-1.5 py-1 wrap-anywhere"><span aria-hidden="true">⚠ </span>{{ warning }}</p>
</template>
