<script setup lang="ts">
import { computed, defineAsyncComponent, ref } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import type { Focus } from "@/document/focus";
import OutlineSplit from "@/outline/OutlineSplit.vue";
import RenderView from "@/outputs/RenderView.vue";
import TokensPanel from "@/tokens/TokensPanel.vue";
import VersionsView from "@/versions/VersionsView.vue";

import AgendaView from "./AgendaView.vue";
import { type Step, unwritten } from "./catalogue";
import DraftDocument from "./DraftDocument.vue";
import DraftNext from "./DraftNext.vue";
import DraftReader from "./DraftReader.vue";
import DraftToolbar from "./DraftToolbar.vue";
import type { Mode } from "./modes";
import type { DraftNextEntry } from "./next";
import ScopeCard from "./ScopeCard.vue";
import ScopeLanguage from "./ScopeLanguage.vue";

const NotWritten = defineAsyncComponent(() => import("@/skeleton/NotWritten.vue"));
const SkeletonStep = defineAsyncComponent(() => import("@/skeleton/SkeletonStep.vue"));
const ChecksView = defineAsyncComponent(() => import("@/checks/ChecksView.vue"));
const StyleView = defineAsyncComponent(() => import("@/style/StyleView.vue"));
const FiguresView = defineAsyncComponent(() => import("@/figures/FiguresView.vue"));
const WorkingNotes = defineAsyncComponent(() => import("@/notes/WorkingNotes.vue"));
const UpkeepView = defineAsyncComponent(() => import("@/upkeep/UpkeepView.vue"));
const CarriesPanel = defineAsyncComponent(() => import("@/carry/CarriesPanel.vue"));

const props = defineProps<{ step: Step; draft: string; entry: StepsEntry | null; mode: Mode; focus?: Focus | null; stage?: StepsEntry["stage"]; bare?: boolean; next?: DraftNextEntry | null }>();
const emit = defineEmits<{ mode: [mode: Mode]; changed: []; select: [step: string] }>();
const shown = ref<{ reload(): Promise<void> | undefined; refresh?(): Promise<void> } | null>(null);
const held = computed(() => (props.step.id === "content" && unwritten(props.stage) ? props.stage! : null));

function moved(): void {
  void shown.value!.refresh!();
  emit("changed");
}

// Another step may be open by now, one with no document of its own.
defineExpose({ reload: () => shown.value?.reload(), refresh: () => shown.value?.refresh?.() });
</script>

<template>
  <div class="flex h-full min-h-0 flex-col gap-3" :data-step-view="step.view" :data-step="step.id">
    <DraftNext v-if="next && (held || step.view !== 'document')" :draft="draft" :next="next" :current="step.id" @select="emit('select', $event)" />
    <AgendaView v-if="step.view === 'agenda'" :key="draft" :step="step" :draft="draft" :entry="entry" @changed="emit('changed')" />
    <OutlineSplit v-else-if="step.view === 'outline'" :draft="draft" :entry="entry" class="min-h-0 flex-1" @changed="emit('changed')" />
    <NotWritten v-else-if="held" :draft="draft" :stage="held" @go="emit('select', 'skeleton')" @kept="emit('changed')" />
    <SkeletonStep v-else-if="step.view === 'skeleton'" :key="`skeleton ${draft}`" ref="shown" :draft="draft" :entry="entry" :mode="mode" :bare="bare" class="min-h-0 flex-1" @mode="emit('mode', $event)" @changed="emit('changed')" />
    <RenderView v-else-if="step.view === 'render'" :key="draft" :draft="draft" />
    <TokensPanel v-else-if="step.view === 'tokens'" :draft="draft" />
    <VersionsView v-else-if="step.view === 'versions'" :key="draft" ref="shown" :draft="draft" @changed="emit('changed')" />
    <ChecksView v-else-if="step.view === 'checks'" :key="draft" ref="shown" :draft="draft" @changed="emit('changed')" />
    <StyleView v-else-if="step.view === 'style'" :key="`style ${draft}`" ref="shown" :draft="draft" :stage="stage" @changed="emit('changed')" />
    <CarriesPanel v-else-if="step.view === 'carries'" :draft="draft" @changed="emit('changed')" />
    <FiguresView v-else-if="step.view === 'figures'" :key="`figures ${draft}`" ref="shown" :draft="draft" @changed="emit('changed')" />
    <WorkingNotes v-else-if="step.view === 'notes'" :key="`notes ${draft}`" ref="shown" :draft="draft" :entry="entry" :mode="mode" @mode="emit('mode', $event)" @changed="emit('changed')" />
    <UpkeepView v-else-if="step.view === 'upkeep'" :key="`upkeep ${draft}`" ref="shown" :draft="draft" @changed="emit('changed')" />
    <DraftDocument v-else :key="step.file ?? 'draft'" ref="shown" :draft="draft" :name="step.file ?? null" :mode="mode" :focus="step.file ? null : focus" :quiet-gate="next?.rule === 'gate'" class="min-h-0 flex-1" @mode="emit('mode', $event)" @saved="emit('changed')">
      <template #toolbar="{ fits, carry, carryBlocked, dirty, expect, reading, editInView }">
        <DraftToolbar :draft="draft" :name="step.file" :mode="mode" :fits="fits" :entry="entry" :expect="expect" :reading="reading" :edit-in-view="editInView" :carry="carry" :carry-blocked="carryBlocked" :dirty="dirty" :references="step.id === 'content'" @mode="emit('mode', $event)" @changed="emit('changed')" @moved="moved" />
        <!-- A line under either list takes no width of its own, so that it never moves the other list to the next line. -->
        <div v-if="step.id === 'scope' && entry" class="mt-1 flex flex-wrap items-start gap-x-4 gap-y-1">
          <ScopeLanguage :draft="draft" :entry="entry" :dirty="dirty" />
          <ScopeCard :draft="draft" :entry="entry" :dirty="dirty" />
        </div>
        <DraftReader v-if="step.id === 'content' && entry?.card" :card="entry.card" />
      </template>
      <template #next="{ showMissing }">
        <DraftNext v-if="next" :draft="draft" :next="next" :current="step.id" @select="emit('select', $event)" @missing="showMissing" />
      </template>
    </DraftDocument>
  </div>
</template>
