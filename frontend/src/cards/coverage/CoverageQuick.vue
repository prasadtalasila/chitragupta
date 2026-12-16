<script setup lang="ts">
import { inject } from "vue";

import { Button } from "@/components/ui/button";

import { COVERAGE, type CoverageCardRow } from "./context";

defineProps<{ row: CoverageCardRow }>();
const coverage = inject(COVERAGE)!;
</script>

<template>
  <span v-if="row.kind === 'judge'" class="flex gap-1">
    <Button size="xs" variant="outline" @click="coverage.see(row.card, row.candidate!)">See source</Button>
    <Button size="xs" variant="outline" :disabled="coverage.busy" @click="coverage.reject(row.card, row.candidate!)">Reject</Button>
  </span>
  <Button v-else-if="row.kind === 'rejected' && row.rejection!.by_card" size="xs" variant="outline" :disabled="coverage.busy" @click="coverage.unreject(row.rejection!.citekey)">Unreject</Button>
</template>
