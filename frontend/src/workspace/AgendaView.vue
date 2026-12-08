<script setup lang="ts">
import { computed } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import RunsView from "@/runs/RunsView.vue";
import AgendaList from "@/steps/AgendaList.vue";

import type { Step } from "./catalogue";

const props = defineProps<{ step: Step; draft: string; entry: StepsEntry | null }>();
const emit = defineEmits<{ changed: [] }>();
const agenda = computed(() => props.entry?.agenda ?? null);
// The baseline is the payload's own filed agenda, never a path the page composes; with none filed there is nothing to recheck.
const runs = computed(() => props.step.runs.filter((run) => agenda.value || run !== "POST /api/review/agenda/baseline"));
const fixed = computed(() => ({ draft: props.draft, ...(agenda.value ? { baseline: agenda.value.path } : {}) }));
</script>

<template>
  <div class="flex flex-col gap-4">
    <RunsView :key="runs.length" :runs="runs" :fixed="fixed" :title="step.label" @wrote="emit('changed')" />
    <section aria-label="Filed agenda" class="flex flex-col gap-2">
      <p v-if="agenda" class="text-muted-foreground text-xs">
        Filed {{ agenda.filed_at }}.<template v-if="agenda.older_than_draft"> The draft changed after this agenda was filed.</template>
      </p>
      <AgendaList :agenda="agenda" :draft="draft" @accepted="emit('changed')" />
    </section>
  </div>
</template>
