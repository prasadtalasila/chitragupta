<script setup lang="ts">
import { computed, ref } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import RunsView from "@/runs/RunsView.vue";

import AgendaView from "./AgendaView.vue";
import type { Step } from "./catalogue";
import DraftDocument from "./DraftDocument.vue";
import DraftToolbar from "./DraftToolbar.vue";
import type { Mode } from "./modes";

const props = defineProps<{ step: Step; draft: string; entry: StepsEntry | null; mode: Mode }>();
const emit = defineEmits<{ mode: [mode: Mode]; changed: [] }>();
const shown = ref<InstanceType<typeof DraftDocument> | null>(null);
const fixed = computed(() => ({ draft: props.draft, drafts: [props.draft], input_path: props.draft }));

defineExpose({ reload: () => shown.value?.reload() });
</script>

<template>
  <div class="flex h-full min-h-0 flex-col gap-3" :data-step-view="step.view" :data-step="step.id">
    <AgendaView v-if="step.view === 'agenda'" :step="step" :draft="draft" :entry="entry" @changed="emit('changed')" />
    <!-- Outline and Retrieval show their commands until their split replaces them. -->
    <RunsView v-else-if="step.view !== 'document' || step.runs.length" :key="step.id" :runs="step.runs" :fixed="fixed" :title="step.label" @wrote="emit('changed')" />
    <DraftDocument v-if="step.view === 'document'" :key="step.file ?? 'draft'" ref="shown" :draft="draft" :name="step.file ?? null" :mode="mode" class="min-h-0 flex-1" @mode="emit('mode', $event)" @saved="emit('changed')">
      <template #toolbar="{ fits }">
        <DraftToolbar :draft="draft" :mode="mode" :fits="fits" :entry="entry" @mode="emit('mode', $event)" @changed="emit('changed')" />
      </template>
    </DraftDocument>
  </div>
</template>
