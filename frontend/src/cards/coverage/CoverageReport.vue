<script setup lang="ts">
import { computed, inject } from "vue";

import { Button } from "@/components/ui/button";

import { COVERAGE } from "./context";

const REPORT = { missing: "Coverage report: none yet", stale: "Coverage report: out of date", current: "Coverage report: current" };

const coverage = inject(COVERAGE)!;
const found = computed(() => coverage.payload);
const running = computed(() => coverage.running || Boolean(found.value?.coverage_running));
</script>

<template>
  <div data-coverage-report-line class="flex flex-wrap items-center gap-1.5">
    <p v-if="found && !found.recorded_queries">Coverage: this draft has no recorded queries in retrieval.md, and none is made up.</p>
    <template v-else-if="found">
      <span data-coverage-report>{{ REPORT[found.report] }}</span>
      <span v-if="running" role="status" class="text-muted-foreground">· coverage is running in the background…</span>
      <Button v-else-if="found.report !== 'current'" size="xs" variant="outline" class="ms-auto" data-run @click="coverage.asking = true">Run coverage…</Button>
    </template>
  </div>
</template>
