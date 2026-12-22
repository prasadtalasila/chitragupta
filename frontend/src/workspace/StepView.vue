<script setup lang="ts">
import { computed, defineAsyncComponent, ref } from "vue";
import { useRoute } from "vue-router";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import type { Focus } from "@/document/focus";
import { tintOf } from "@/document/tint";
import OutlineSplit from "@/outline/OutlineSplit.vue";
import RenderView from "@/outputs/RenderView.vue";
import RunsView from "@/runs/RunsView.vue";
import TokensPanel from "@/tokens/TokensPanel.vue";
import VersionsView from "@/versions/VersionsView.vue";

import AgendaView from "./AgendaView.vue";
import type { Step } from "./catalogue";
import DraftDocument from "./DraftDocument.vue";
import DraftToolbar from "./DraftToolbar.vue";
import type { Mode } from "./modes";

const CarriesPanel = defineAsyncComponent(() => import("@/carry/CarriesPanel.vue"));

const props = defineProps<{ step: Step; draft: string; entry: StepsEntry | null; mode: Mode; focus?: Focus | null }>();
const emit = defineEmits<{ mode: [mode: Mode]; changed: [] }>();
const shown = ref<InstanceType<typeof DraftDocument> | null>(null);
const logs = computed(() => props.step.runs.filter((run) => run.startsWith("POST ")));
const fixed = computed(() => ({ draft: props.draft, drafts: [props.draft], input_path: props.draft }));
const route = useRoute();
// A version the Versions table chose, filled in on the step it opened.
const preset = computed(() => Object.fromEntries(["against", "version", "at"].flatMap((name) => (typeof route.query[name] === "string" ? [[name, route.query[name]]] : []))));

// A declaration leaves the text as it was, which is all Read view watches: its tint would name the old authors.
function wrote(): void {
  if (props.step.id === "declare-author") tintOf(props.draft).on = false;
  emit("changed");
}

defineExpose({ reload: () => shown.value?.reload() });
</script>

<template>
  <div class="flex h-full min-h-0 flex-col gap-3" :data-step-view="step.view" :data-step="step.id">
    <AgendaView v-if="step.view === 'agenda'" :step="step" :draft="draft" :entry="entry" @changed="emit('changed')" />
    <template v-else-if="step.view === 'outline' || step.view === 'retrieval'">
      <details v-if="logs.length" data-retrieval-logs class="shrink-0 text-sm">
        <summary class="cursor-pointer">Record a search in the dossier's log</summary>
        <RunsView :runs="logs" :fixed="fixed" :title="`${step.label} logs`" class="mt-2" @wrote="emit('changed')" />
      </details>
      <OutlineSplit :key="step.id" :draft="draft" :left="step.view === 'outline' ? 'paper' : 'retrieval'" class="min-h-0 flex-1" @changed="emit('changed')" />
    </template>
    <RenderView v-else-if="step.view === 'render'" :key="draft" :draft="draft" @wrote="emit('changed')" />
    <TokensPanel v-else-if="step.view === 'tokens'" :draft="draft" />
    <VersionsView v-else-if="step.view === 'versions'" :key="draft" :draft="draft" />
    <CarriesPanel v-else-if="step.view === 'carries'" :draft="draft" @changed="emit('changed')" />
    <RunsView v-else-if="step.view !== 'document' || step.runs.length" :key="step.id" :runs="step.runs" :fixed="fixed" :preset="preset" :title="step.label" @wrote="wrote" />
    <DraftDocument v-if="step.view === 'document'" :key="step.file ?? 'draft'" ref="shown" :draft="draft" :name="step.file ?? null" :mode="mode" :focus="step.file ? null : focus" class="min-h-0 flex-1" @mode="emit('mode', $event)" @saved="emit('changed')">
      <template #toolbar="{ fits, carry, carryBlocked }">
        <DraftToolbar :draft="draft" :mode="mode" :fits="fits" :entry="entry" :carry="carry" :carry-blocked="carryBlocked" @mode="emit('mode', $event)" @changed="emit('changed')" />
      </template>
    </DraftDocument>
  </div>
</template>
