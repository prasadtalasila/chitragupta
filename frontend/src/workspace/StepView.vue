<script setup lang="ts">
import { computed, defineAsyncComponent, ref } from "vue";
import { useRoute } from "vue-router";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import type { Focus } from "@/document/focus";
import OutlineSplit from "@/outline/OutlineSplit.vue";
import RenderView from "@/outputs/RenderView.vue";
import RunsView from "@/runs/RunsView.vue";
import TokensPanel from "@/tokens/TokensPanel.vue";
import VersionsView from "@/versions/VersionsView.vue";

import AgendaView from "./AgendaView.vue";
import { type Step, unwritten } from "./catalogue";
import DraftDocument from "./DraftDocument.vue";
import DraftToolbar from "./DraftToolbar.vue";
import type { Mode } from "./modes";

const NotWritten = defineAsyncComponent(() => import("@/skeleton/NotWritten.vue"));
const SkeletonStep = defineAsyncComponent(() => import("@/skeleton/SkeletonStep.vue"));
const ChecksView = defineAsyncComponent(() => import("@/checks/ChecksView.vue"));
const CarriesPanel = defineAsyncComponent(() => import("@/carry/CarriesPanel.vue"));

const props = defineProps<{ step: Step; draft: string; entry: StepsEntry | null; mode: Mode; focus?: Focus | null; stage?: StepsEntry["stage"]; bare?: boolean }>();
const emit = defineEmits<{ mode: [mode: Mode]; changed: []; select: [step: string] }>();
const shown = ref<{ reload(): Promise<void> | undefined } | null>(null);
const held = computed(() => (props.step.id === "content" && unwritten(props.stage) ? props.stage! : null));
const logs = computed(() => props.step.runs.filter((run) => run.startsWith("POST ")));
const fixed = computed(() => ({ draft: props.draft, drafts: [props.draft], input_path: props.draft }));
const route = useRoute();
// The version whose row opened Declare author; its author is most often the agents.
const preset = computed(() => ({
  ...(props.step.id === "declare-author" ? { author: "agents" } : {}),
  ...(typeof route.query.at === "string" ? { at: route.query.at } : {}),
}));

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
    <NotWritten v-else-if="held" :draft="draft" :stage="held" @go="emit('select', 'skeleton')" @kept="emit('changed')" />
    <SkeletonStep v-else-if="step.view === 'skeleton'" :key="`skeleton ${draft}`" ref="shown" :draft="draft" :entry="entry" :mode="mode" :bare="bare" class="min-h-0 flex-1" @mode="emit('mode', $event)" @changed="emit('changed')" />
    <RenderView v-else-if="step.view === 'render'" :key="draft" :draft="draft" @wrote="emit('changed')" />
    <TokensPanel v-else-if="step.view === 'tokens'" :draft="draft" />
    <VersionsView v-else-if="step.view === 'versions'" :key="draft" ref="shown" :draft="draft" @changed="emit('changed')" />
    <ChecksView v-else-if="step.view === 'checks'" :key="draft" ref="shown" :draft="draft" @changed="emit('changed')" />
    <CarriesPanel v-else-if="step.view === 'carries'" :draft="draft" @changed="emit('changed')" />
    <RunsView v-else-if="step.view !== 'document' || step.runs.length" :key="step.id" :runs="step.runs" :fixed="fixed" :preset="preset" :title="step.label" @wrote="emit('changed')" />
    <DraftDocument v-if="step.view === 'document' && !held" :key="step.file ?? 'draft'" ref="shown" :draft="draft" :name="step.file ?? null" :mode="mode" :focus="step.file ? null : focus" class="min-h-0 flex-1" @mode="emit('mode', $event)" @saved="emit('changed')">
      <template #toolbar="{ fits, carry, carryBlocked, dirty, expect }">
        <DraftToolbar :draft="draft" :mode="mode" :fits="fits" :entry="entry" :expect="expect" :carry="carry" :carry-blocked="carryBlocked" :dirty="dirty" @mode="emit('mode', $event)" @changed="emit('changed')" />
      </template>
    </DraftDocument>
  </div>
</template>
