<script setup lang="ts">
defineProps<{ inLedger: boolean | null }>();
</script>

<template>
  <p v-if="inLedger === false" class="text-destructive text-xs font-medium">Not parsed in the ledger: do not cite</p>
</template>
