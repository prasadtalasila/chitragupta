<script setup lang="ts">
defineProps<{ row: any }>();
const TONES: Record<string, string> = { copied: "bg-rejected text-rejected-foreground", "near copy": "bg-rejected text-rejected-foreground", restated: "bg-kept text-kept-foreground", "restated, cited": "bg-muted text-muted-foreground", accepted: "bg-muted text-muted-foreground" };
</script>
<template>
  <span class="truncate font-semibold">{{ row.f.citekey }} · p. {{ row.f.page }}</span>
  <span :class="['ms-auto shrink-0 rounded px-1 font-medium', TONES[row.state]]">{{ row.state }}</span>
</template>
