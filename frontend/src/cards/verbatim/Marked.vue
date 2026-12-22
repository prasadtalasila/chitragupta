<script setup lang="ts">
import type { Marked } from "@/api/generated/review/verbatim-cards";

defineOptions({ name: "MarkedRuns" });
defineProps<{ runs: readonly Marked[] }>();
</script>

<template>
  <template v-for="(run, index) in runs" :key="index">
    <strong v-if="run.mark === 'changed'">{{ run.text }}</strong>
    <em v-else-if="run.mark === 'dropped'">{{ run.text }}</em>
    <template v-else>{{ run.text }}</template>
  </template>
</template>
