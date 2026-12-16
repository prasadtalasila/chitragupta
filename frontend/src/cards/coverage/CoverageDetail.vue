<script setup lang="ts">
import { computed, inject } from "vue";

import { Button } from "@/components/ui/button";

import { COVERAGE, type CoverageCardRow } from "./context";

const PLACED: Record<string, string> = {
  exact: "the section it was run for",
  outline: "outline.md",
  heading: "the heading's own words",
  text: "matching the query to this section's text",
  none: "no single section fits it",
};

const props = defineProps<{ row: CoverageCardRow }>();
const coverage = inject(COVERAGE)!;
const methods = computed(() => new Map(props.row.card.queries.map((one) => [one.query, PLACED[one.method]])));
</script>

<template>
  <div v-if="row.kind === 'judge'" class="flex flex-col gap-1.5">
    <p class="font-semibold">{{ row.candidate!.title }}</p>
    <ul data-found-by class="flex flex-col gap-0.5">
      <li v-for="hit in row.candidate!.queries" :key="hit.query">
        rank {{ hit.rank }} · “{{ hit.query }}”<span v-if="methods.get(hit.query)" class="text-muted-foreground"> · placed here by {{ methods.get(hit.query) }}</span>
      </li>
    </ul>
    <div class="flex flex-wrap gap-1.5">
      <Button size="xs" @click="coverage.see(row.card, row.candidate!)">See source</Button>
      <Button size="xs" variant="outline" :disabled="coverage.busy" @click="coverage.reject(row.card, row.candidate!)">Reject</Button>
    </div>
  </div>
  <p v-else-if="row.kind === 'rejected'" class="text-muted-foreground">Rejected under “{{ row.rejection!.query }}”.</p>
</template>
