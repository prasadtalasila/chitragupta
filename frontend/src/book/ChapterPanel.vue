<script setup lang="ts">
import { computed, ref, watch } from "vue";

import type { ChapterRow, SpecPipelinePayload } from "@/api/generated/draft/spec/status";
import ActionsBar from "@/actions/ActionsBar.vue";
import ResultSheet from "@/actions/ResultSheet.vue";
import type { ActionId } from "@/actions/actions";
import { Button } from "@/components/ui/button";
import AgendaList from "@/steps/AgendaList.vue";
import ConfirmBind from "@/steps/ConfirmBind.vue";
import { STAGE_MARKS } from "@/steps/marks";
import { useStepsStore } from "@/stores/steps";

import { CHAPTER_MARKS } from "./marks";

const props = defineProps<{ pipeline: SpecPipelinePayload; chapter: ChapterRow; busy: Partial<Record<ActionId, boolean>> }>();
const emit = defineEmits<{ run: [id: ActionId] }>();
const steps = useStepsStore();
const confirming = ref(false);
// One unit per chapter as the outline is written today; the first is the one shown.
const unit = computed(() => props.pipeline.units!.units.find((row) => row.id === props.chapter.units[0])!);
const agendaOpen = ref(false);
// Set by the immediate refresh below before the first render.
const entry = computed(() => steps.drafts[unit.value.draft]!.entry);

function run(id: ActionId): void {
  if (id === "show-agenda") agendaOpen.value = true;
  else emit("run", id);
}

watch(() => unit.value.draft, (draft) => void steps.refresh(draft), { immediate: true });
</script>

<template>
  <div class="flex flex-col gap-3 text-sm">
    <h3 class="font-semibold">{{ chapter.title }} <span class="text-muted-foreground text-xs">({{ CHAPTER_MARKS[chapter.state].words }})</span></h3>
    <p class="text-muted-foreground text-xs">{{ unit.draft }}</p>
    <ul class="flex flex-wrap gap-2" aria-label="Chapter checks">
      <li v-if="entry?.gate" class="rounded-md border px-2 py-1">Gate: {{ entry.gate.ok ? "OK" : "FAIL" }}</li>
      <li v-else-if="entry?.gate_problem" class="rounded-md border px-2 py-1">Gate: unknown</li>
      <li v-if="entry?.agenda" class="rounded-md border px-2 py-1">Agenda: {{ entry.agenda.items.length }} open</li>
      <li v-for="stage in entry?.stages ?? []" :key="stage.id" class="rounded-md border px-2 py-1">{{ stage.label }}: {{ STAGE_MARKS[stage.state].words }}</li>
    </ul>
    <p v-if="entry && !entry.known">{{ entry.reason }}</p>
    <Button class="self-start" @click="confirming = true">Open chapter ▸</Button>
    <ConfirmBind v-model:open="confirming" :draft="unit.draft" :title="chapter.title" />
    <ActionsBar where="chapter" :busy="busy" @run="run" />
    <ResultSheet v-model:open="agendaOpen" :result="{ title: 'Agenda', lines: [], problem: null }">
      <AgendaList :agenda="entry?.agenda ?? null" :draft="unit.draft" @accepted="steps.refresh(unit.draft)" />
    </ResultSheet>
  </div>
</template>
