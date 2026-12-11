<script setup lang="ts">
defineProps<{ verdict: string }>();
</script>

<template>
  <span data-pill :class="verdict === 'rejected' ? 'bg-rejected text-rejected-foreground' : 'bg-kept text-kept-foreground'" class="rounded px-1.5 py-0.5 text-[11px] font-semibold tracking-wider">{{ verdict.toUpperCase() }}</span>
</template>
