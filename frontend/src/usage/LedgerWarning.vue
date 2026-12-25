<script setup lang="ts">
defineProps<{ inLedger: boolean | null }>();
</script>

<template>
  <p v-if="inLedger === false" class="text-destructive text-xs font-medium">Not a parsed paper in your corpus: do not cite</p>
</template>
