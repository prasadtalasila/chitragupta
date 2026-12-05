<script setup lang="ts">
import { ArrowLeft } from "lucide-vue-next";
import { computed, defineAsyncComponent, onBeforeUnmount, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { ActionId } from "@/actions/actions";
import { UNAVAILABLE, WHY_ID } from "@/actions/actions";
import { gateLines, outlineLines, synthesisLines } from "@/actions/lines";
import ResultSheet from "@/actions/ResultSheet.vue";
import { useReads } from "@/actions/useReads";
import { postWrite } from "@/api/outputs";
import { authoredShown, confirmThen } from "@/authored/confirm";
import { checkOutline, gate, synthesis } from "@/api/reads";
import { writeView } from "@/commands/specs";
import { filesOf } from "@/outputs/files";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import CorpusPane from "@/panes/CorpusPane.vue";
import AgendaList from "@/steps/AgendaList.vue";
import BindBanner from "@/steps/BindBanner.vue";
import StepBody from "@/steps/StepBody.vue";
import StepsIcons from "@/steps/StepsIcons.vue";
import StepsRail from "@/steps/StepsRail.vue";
import { useOutlinePaper } from "@/steps/useOutlinePaper";
import { useAgentStore } from "@/stores/agent";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";
import { useStepsStore } from "@/stores/steps";

// Loaded with the Outline step, with the reader it opens.
const OutlineBody = defineAsyncComponent(() => import("@/steps/OutlineBody.vue"));
// Loaded only when Edit opens it: CodeMirror stays out of the initial JS.
const DraftEditor = defineAsyncComponent(() => import("@/editor/DraftEditor.vue"));

const STAGES = ["scope", "evidence", "outline", "draft", "check", "output"];

const route = useRoute();
const router = useRouter();
const steps = useStepsStore();
const layout = useLayoutStore();
const shell = useShellStore();
const agent = useAgentStore();
const reads = useReads();
const agendaOpen = ref(false);
const editOpen = ref(false);
const bodyOpen = ref(false);

const draft = computed(() => String(route.params.draft));
const load = computed(() => steps.drafts[draft.value]);
const entry = computed(() => load.value?.entry ?? null);
// The core's title once the steps load; the path until then, and for a draft no longer on disk.
const title = computed(() => entry.value?.title ?? draft.value);
// A link may name a step before the steps load: the Outline step's Corpus and Paper need no steps to work.
const selected = computed(() => {
  const asked = route.query.step;
  if (typeof asked === "string" && STAGES.includes(asked)) return asked;
  return entry.value?.current ?? "scope";
});
const outline = computed(() => selected.value === "outline");
const { paper, openPaper } = useOutlinePaper();
const stage = computed(() => entry.value?.stages.find((found) => found.id === selected.value) ?? null);
// Continue names the stage's first task not done, or its first when every one is; read only with stages drawn.
const nextTask = computed(() => {
  const tasks = stage.value!.tasks;
  return tasks.find((task) => task.state !== "done") ?? tasks[0];
});
const gates = computed(() => agent.items.filter((item) => item.kind === "gate" && item.gate.draft === draft.value).length);

watch(draft, (found) => void steps.refresh(found), { immediate: true });
// A document with no dossier is not a draft: it never keeps the draft screen.
watch(entry, (found) => {
  if (!found?.dossier_missing) return;
  shell.landingNotice = `${draft.value.split("/").pop()} is not a draft: it has no dossier. Start it from a card to create one.`;
  void router.replace("/");
});
// A bound draft's rail follows the agent's edits: each gate the agent runs on it is a refresh.
watch(gates, () => void steps.refresh(draft.value));
watch(outline, (shown) => layout.setInner(shown ? "corpus" : null), { immediate: true });
onBeforeUnmount(() => layout.setInner(null));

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

// Each write's route and the body it sends, from the payload's own draft; the result lists the files it wrote.
const WRITES: Partial<Record<ActionId, [string, string, (draft: string) => Record<string, unknown>]>> = {
  render: ["Render", "/api/draft/render", (path) => ({ input_path: path, output_format: "pdf" })],
  redline: ["Redline", "/api/draft/diff/redline", (path) => ({ draft: path })],
  evidence: ["Evidence", "/api/draft/evidence", (path) => ({ draft: path })],
  "rerun-agenda": ["Rerun agenda", "/api/review/agenda", (path) => ({ draft: path })],
  // The baseline is the payload's own filed agenda, never a path the page composes.
  "recheck-agenda": ["Recheck agenda", "/api/review/agenda/baseline", (path) => ({ draft: path, baseline: entry.value!.agenda!.path })],
};

async function written(path: string, body: Record<string, unknown>) {
  const view = writeView(path);
  const payload = await postWrite(view, body);
  void steps.refresh(draft.value);
  return { lines: payload.notes as string[], files: filesOf(payload, view.files) };
}

async function snapshot() {
  const label = { name: "label", label: "Label", required: true };
  const result = await confirmThen("/api/draft/dossier/snapshot", { draft: draft.value }, { action: "Take snapshot", field: label });
  if (result === null) return null;
  void steps.refresh(draft.value);
  return authoredShown(result, `Snapshot ${String(result.payload.label)} taken.`);
}

async function outlineFromDraft() {
  const result = await confirmThen("/api/draft/dossier/skeleton", { draft: draft.value }, { action: "Write the outline" });
  if (result === null) return null;
  void steps.refresh(draft.value);
  return authoredShown(result, `Wrote ${String(result.payload.outline)}.`);
}

async function references() {
  const result = await confirmThen("/api/draft/references", { draft: draft.value }, { action: "Write the references" });
  if (result === null) return null;
  void steps.refresh(draft.value);
  return authoredShown(result, `Wrote ${(result.payload.citekeys as string[]).length} references.`);
}

function run(id: ActionId): void {
  if (id === "status") void steps.refresh(draft.value);
  else if (id === "edit") editOpen.value = true;
  else if (id === "references") void reads.write(id, "References", references);
  else if (id === "snapshot") void reads.write(id, "Snapshot", snapshot);
  else if (id === "outline-from-draft") void reads.write(id, "Outline from draft", outlineFromDraft);
  else if (id === "show-agenda") agendaOpen.value = true;
  else if (WRITES[id]) {
    const [title, path, body] = WRITES[id];
    void reads.write(id, title, () => written(path, body(draft.value)));
  } else {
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
    <template #inner>
      <CorpusPane :open-paper="openPaper" :open-key="paper" />
    </template>
    <template #flex>
      <PaneSection pane="step" :title="title" lead>
        <BindBanner :draft="draft" :title="title" />
        <div role="status" :aria-busy="load?.state === 'loading' || undefined" class="text-sm">
          <p v-if="load?.state === 'loading' && !entry">Loading the draft's steps…</p>
          <p v-else-if="load?.state === 'error'">{{ load.problem }}</p>
          <p v-else-if="load?.state === 'offline'">The server is not answering; these steps were loaded earlier.</p>
        </div>
        <p v-if="entry && !entry.known" class="py-2">{{ entry.reason }}</p>
        <template v-if="layout.tier === 'narrow' && entry?.stages.length && !bodyOpen">
          <StepsRail :entry="entry" :selected="selected" @select="select" />
          <Button v-if="nextTask" class="mt-3 min-h-11" @click="bodyOpen = true">Continue: {{ nextTask.label }}</Button>
        </template>
        <template v-else>
          <Button v-if="layout.tier === 'narrow' && entry?.stages.length" variant="outline" size="sm" class="mb-2 min-h-11" @click="bodyOpen = false">
            <ArrowLeft aria-hidden="true" />Steps
          </Button>
          <StepBody v-if="entry && stage" :entry="entry" :stage="stage" :busy="reads.busy" @run="run">
            <OutlineBody v-if="outline" />
          </StepBody>
          <OutlineBody v-else-if="outline" />
        </template>
        <p :id="WHY_ID" hidden>{{ UNAVAILABLE }}</p>
      </PaneSection>
    </template>
  </ScreenLayout>
  <ResultSheet v-model:open="reads.open.value" :result="reads.result.value" />
  <Sheet v-model:open="editOpen">
    <SheetContent side="right" class="flex w-full flex-col gap-2 p-4 sm:max-w-4xl">
      <SheetTitle>Edit {{ title }}</SheetTitle>
      <SheetDescription class="sr-only">The draft's text; every save is gated.</SheetDescription>
      <DraftEditor v-if="editOpen" :draft="draft" @saved="steps.refresh(draft)" />
    </SheetContent>
  </Sheet>
  <ResultSheet v-model:open="agendaOpen" :result="{ title: 'Agenda', lines: [], problem: null }">
    <AgendaList :agenda="entry?.agenda ?? null" :draft="draft" @accepted="steps.refresh(draft)" />
  </ResultSheet>
</template>
