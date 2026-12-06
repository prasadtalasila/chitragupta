<script setup lang="ts">
import type { StepsEntry, StepStage } from "@/api/generated/draft/dossier/status";

import { STAGE_MARKS, TASK_MARKS } from "./marks";

defineProps<{ entry: StepsEntry; stage: StepStage }>();
</script>

<template>
  <div class="flex flex-col gap-3">
    <h3 class="font-semibold">{{ stage.label }} <span class="text-muted-foreground text-xs" :class="STAGE_MARKS[stage.state].quiet && 'sr-only'">({{ STAGE_MARKS[stage.state].words }})</span></h3>
    <ul class="flex flex-col gap-3">
      <li v-for="task in stage.tasks" :key="task.id" :data-task="task.id" class="flex flex-col gap-1 border-b pb-2 last:border-b-0">
        <p><span aria-hidden="true" class="me-1">{{ TASK_MARKS[task.state].icon }}</span>{{ task.label }} <span class="text-muted-foreground text-xs" :class="TASK_MARKS[task.state].quiet && 'sr-only'">({{ TASK_MARKS[task.state].words }})</span></p>
        <p class="text-muted-foreground text-xs">{{ task.evidence }}</p>
      </li>
    </ul>
    <div v-if="stage.id === 'check'" data-check-summary class="flex flex-col gap-1 text-xs">
      <p v-if="entry.gate">The gate: {{ entry.gate.ok ? "OK" : "FAIL" }}, {{ entry.gate.citations }} citations.</p>
      <p v-else-if="entry.gate_problem">The gate: {{ entry.gate_problem }}</p>
      <template v-if="entry.agenda">
        <p>{{ stage.findings }} open in the agenda filed {{ entry.agenda.filed_at }}.</p>
        <p v-if="entry.agenda.older_than_draft">The draft changed after this agenda was filed.</p>
      </template>
    </div>
  </div>
</template>
