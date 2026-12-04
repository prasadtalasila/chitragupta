<script setup lang="ts">
import type { StepsEntry, StepStage } from "@/api/generated/draft/dossier/status";
import ActionsBar from "@/actions/ActionsBar.vue";
import type { ActionId } from "@/actions/actions";
import { RouterLink } from "vue-router";

import { Button } from "@/components/ui/button";
import { viewLink } from "@/stores/commands";
import { useShellStore } from "@/stores/shell";

import { STAGE_MARKS, TASK_MARKS } from "./marks";

defineProps<{ entry: StepsEntry; stage: StepStage; busy: Partial<Record<ActionId, boolean>> }>();
const emit = defineEmits<{ run: [id: ActionId] }>();
const shell = useShellStore();

async function copy(command: string): Promise<void> {
  shell.said = "";
  await navigator.clipboard.writeText(`python -m chitragupta.${command}`);
  shell.said = `Copied ${command}`;
}
</script>

<template>
  <div class="flex flex-col gap-3">
    <h3 class="font-semibold">{{ stage.label }} <span class="text-muted-foreground text-xs">({{ STAGE_MARKS[stage.state].words }})</span></h3>
    <slot />
    <ul class="flex flex-col gap-3">
      <li v-for="task in stage.tasks" :key="task.id" :data-task="task.id" class="flex flex-col gap-1 border-b pb-2 last:border-b-0">
        <p><span aria-hidden="true" class="me-1">{{ TASK_MARKS[task.state].icon }}</span>{{ task.label }} <span class="text-muted-foreground text-xs">({{ TASK_MARKS[task.state].words }})</span></p>
        <p class="text-muted-foreground text-xs">{{ task.evidence }}</p>
        <div v-for="command in task.commands" :key="command" class="flex items-center gap-2">
          <code class="text-xs">{{ command }}</code>
          <Button variant="ghost" size="sm" :aria-label="`Copy ${command}`" @click="copy(command)">Copy</Button>
          <Button v-if="viewLink(command, entry.draft)" variant="ghost" size="sm" as-child>
            <RouterLink :to="viewLink(command, entry.draft)!" :aria-label="`Open ${command}`">Open</RouterLink>
          </Button>
        </div>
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
    <ActionsBar :where="stage.id" :busy="busy" :hidden="entry.agenda ? [] : ['recheck-agenda']" @run="(id) => emit('run', id)" />
  </div>
</template>
