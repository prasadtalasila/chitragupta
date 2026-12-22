<script setup lang="ts">
defineProps<{ row: any }>();
</script>
<template>
  <span class="shrink-0 rounded px-1 font-medium" :style="{ background: 'light-dark(oklch(0.95 0.04 70), oklch(0.34 0.06 70))', color: 'light-dark(oklch(0.45 0.11 60), oklch(0.88 0.08 75))' }">{{ row.c.kind }}</span>
  <span class="truncate">{{ row.c.text }}</span>
</template>
