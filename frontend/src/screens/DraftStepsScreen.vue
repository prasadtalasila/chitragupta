<script setup lang="ts">
import { ArrowLeft } from "lucide-vue-next";
import { computed, defineAsyncComponent, onBeforeUnmount, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { ActionId } from "@/actions/actions";
import { UNAVAILABLE, WHY_ID } from "@/actions/actions";
import { gateLines, outlineLines, synthesisLines } from "@/actions/lines";
import ResultSheet from "@/actions/ResultSheet.vue";
import { useReads } from "@/actions/useReads";
import { checkOutline, gate, synthesis } from "@/api/reads";
import { Button } from "@/components/ui/button";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import AgendaList from "@/steps/AgendaList.vue";
import BindBanner from "@/steps/BindBanner.vue";
import StepBody from "@/steps/StepBody.vue";
import StepsIcons from "@/steps/StepsIcons.vue";
import StepsRail from "@/steps/StepsRail.vue";
import { useAgentStore } from "@/stores/agent";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";
import { useStepsStore } from "@/stores/steps";

// Loaded with the Outline step, with the reader it opens.
const OutlineBody = defineAsyncComponent(() => import("@/steps/OutlineBody.vue"));

const CORPUS_COLUMN = 260;

const route = useRoute();
const router = useRouter();
const steps = useStepsStore();
const layout = useLayoutStore();
const shell = useShellStore();
const agent = useAgentStore();
const reads = useReads();
const agendaOpen = ref(false);
const bodyOpen = ref(false);

const draft = computed(() => String(route.params.draft));
const load = computed(() => steps.drafts[draft.value]);
const entry = computed(() => load.value?.entry ?? null);
const selected = computed(() => {
  const asked = route.query.step;
  const stages = entry.value?.stages ?? [];
  if (typeof asked === "string" && stages.some((stage) => stage.id === asked)) return asked;
  return entry.value?.current ?? "scope";
});
const stage = computed(() => entry.value?.stages.find((found) => found.id === selected.value) ?? null);
// Continue names the stage's first task not done, or its first when every one is.
const nextTask = computed(() => {
  const tasks = stage.value?.tasks ?? [];
  return tasks.find((task) => task.state !== "done") ?? tasks[0];
});
const gates = computed(() => agent.items.filter((item) => item.kind === "gate" && item.gate.draft === draft.value).length);

watch(draft, (found) => void steps.refresh(found), { immediate: true });
// A bound draft's rail follows the agent's edits: each gate the agent runs on it is a refresh.
watch(gates, () => void steps.refresh(draft.value));
watch(() => selected.value === "outline", (outline) => layout.setExtra(outline ? CORPUS_COLUMN : 0), { immediate: true });
onBeforeUnmount(() => layout.setExtra(0));

function select(id: string): void {
  shell.corpusDrawerOpen = false;
  void router.replace({ path: route.path, query: { ...route.query, step: id } });
}

function openRail(id: string | null): void {
  if (id) select(id);
  shell.corpusDrawerOpen = true;
}

const READS: Partial<Record<ActionId, [string, (draft: string) => Promise<readonly string[]>]>> = {
  "check-outline": ["Check outline", async (path) => outlineLines(await checkOutline(path))],
  gate: ["Gate", async (path) => gateLines(await gate(path))],
  synthesis: ["Synthesis", async (path) => synthesisLines(await synthesis(path))],
};

function run(id: ActionId): void {
  if (id === "status") void steps.refresh(draft.value);
  else if (id === "show-agenda") agendaOpen.value = true;
  else {
    const [title, fetch] = READS[id]!;
    void reads.read(id, title, () => fetch(draft.value));
  }
}
</script>

<template>
  <ScreenLayout screen="draft" side-title="Draft steps">
    <template #side>
      <PaneSection pane="rail" title="Steps">
        <StepsRail v-if="entry" :entry="entry" :selected="selected" @select="select" />
      </PaneSection>
    </template>
    <template #strip>
      <StepsIcons :entry="entry" @open="openRail" />
    </template>
    <template #flex>
      <PaneSection pane="step" :title="draft" lead>
        <BindBanner :draft="draft" />
        <div role="status" :aria-busy="load?.state === 'loading' || undefined" class="text-sm">
          <p v-if="load?.state === 'loading' && !entry">Loading the draft's steps…</p>
          <p v-else-if="load?.state === 'error'">{{ load.problem }}</p>
          <p v-else-if="load?.state === 'offline'">The server is not answering; these steps were loaded earlier.</p>
        </div>
        <p v-if="entry && !entry.known" class="py-2">{{ entry.reason }}</p>
        <template v-if="layout.tier === 'narrow' && entry && !bodyOpen">
          <StepsRail :entry="entry" :selected="selected" @select="select" />
          <Button v-if="nextTask" class="mt-3 min-h-11" @click="bodyOpen = true">Continue: {{ nextTask.label }}</Button>
        </template>
        <template v-else-if="entry && stage">
          <Button v-if="layout.tier === 'narrow'" variant="outline" size="sm" class="mb-2 min-h-11" @click="bodyOpen = false">
            <ArrowLeft aria-hidden="true" />Steps
          </Button>
          <StepBody :entry="entry" :stage="stage" :busy="reads.busy" @run="run">
            <OutlineBody v-if="stage.id === 'outline'" />
          </StepBody>
        </template>
        <p :id="WHY_ID" hidden>{{ UNAVAILABLE }}</p>
      </PaneSection>
    </template>
  </ScreenLayout>
  <ResultSheet v-model:open="reads.open.value" :result="reads.result.value" />
  <ResultSheet v-model:open="agendaOpen" :result="{ title: 'Agenda', lines: [], problem: null }">
    <AgendaList :agenda="entry?.agenda ?? null" />
  </ResultSheet>
</template>
