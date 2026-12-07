<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { ActionId } from "@/actions/actions";
import { gateLines, outlineLines, synthesisLines } from "@/actions/lines";
import ResultSheet from "@/actions/ResultSheet.vue";
import { useReads } from "@/actions/useReads";
import { postWrite } from "@/api/outputs";
import { checkOutline, gate, synthesis } from "@/api/reads";
import { authoredShown, confirmThen } from "@/authored/confirm";
import { writeView } from "@/commands/specs";
import { useShortcuts } from "@/composables/useShortcuts";
import { storageOf, writeItem } from "@/lib/storage";
import { filesOf } from "@/outputs/files";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import AgendaList from "@/steps/AgendaList.vue";
import StepsIcons from "@/steps/StepsIcons.vue";
import { useAgentStore } from "@/stores/agent";
import { logged } from "@/stores/console";
import { useGateMarksStore } from "@/stores/gateMarks";
import { useShellStore } from "@/stores/shell";
import { useStepsStore } from "@/stores/steps";
import DraftDocument from "@/workspace/DraftDocument.vue";
import DraftToolbar from "@/workspace/DraftToolbar.vue";
import { LAST_DRAFT_KEY, type Mode, modeOf, OLD_STEPS, STAGE_OF } from "@/workspace/modes";
import StepsSide from "@/workspace/StepsSide.vue";

const route = useRoute();
const router = useRouter();
const steps = useStepsStore();
const shell = useShellStore();
const agent = useAgentStore();
const gates = useGateMarksStore();
const reads = useReads();
const agendaOpen = ref(false);
const shown = ref<InstanceType<typeof DraftDocument> | null>(null);

const draft = computed(() => String(route.params.draft));
const load = computed(() => steps.drafts[draft.value]);
const entry = computed(() => load.value?.entry ?? null);
// The core's title once the steps load; the path until then, and for a draft no longer on disk.
const title = computed(() => entry.value?.title ?? draft.value);
const stepId = computed(() => (typeof route.query.step === "string" && route.query.step) || "content");
const mode = computed(() => modeOf(route.query.mode));
const selected = computed(() => STAGE_OF[stepId.value] ?? "draft");
const stage = computed(() => entry.value?.stages.find((found) => found.id === selected.value) ?? null);
const gatesRun = computed(() => agent.items.filter((item) => item.kind === "gate" && item.gate.draft === draft.value).length);

function setQuery(changes: Record<string, string | undefined>): void {
  void router.replace({ path: route.path, query: { ...route.query, ...changes } });
}

// A link from before the workspace names the old screen's stage; it is the step that stage became.
watch(
  () => route.query.step,
  (asked) => {
    if (typeof asked === "string" && asked in OLD_STEPS && OLD_STEPS[asked] !== asked) setQuery({ step: OLD_STEPS[asked] });
  },
  { immediate: true },
);
watch(
  draft,
  (found) => {
    void steps.refresh(found);
    writeItem(storageOf(window, "localStorage"), LAST_DRAFT_KEY, found);
  },
  { immediate: true },
);
// A document with no dossier is not a draft: it never keeps the draft screen.
watch(entry, (found) => {
  if (!found?.dossier_missing) return;
  shell.landingNotice = `${draft.value.split("/").pop()} is not a draft: it has no dossier. Start it from a card to create one.`;
  void router.replace("/");
});
// A bound draft follows the agent's edits: each gate the agent runs on it is a refresh.
watch(gatesRun, () => {
  void steps.refresh(draft.value);
  void shown.value?.reload();
});

function choose(next: Mode): void {
  setQuery({ mode: next === "read" ? undefined : next });
}

function select(id: string): void {
  shell.corpusDrawerOpen = false;
  setQuery({ step: OLD_STEPS[id] });
}

function openRail(id: string | null): void {
  if (id) select(id);
  shell.corpusDrawerOpen = true;
}

useShortcuts((action) => {
  if (action !== "mode") return false;
  choose(mode.value === "edit" ? "read" : "edit");
  return true;
});

const READS: Partial<Record<ActionId, [string, (draft: string) => Promise<readonly string[]>]>> = {
  "check-outline": ["Check outline", async (path) => outlineLines(await logged("draft dossier outline", checkOutline(path)))],
  gate: [
    "Gate",
    async (path) => {
      const found = await logged("draft gate", gate(path));
      gates.gated(path, found);
      return gateLines(found);
    },
  ],
  synthesis: ["Synthesis", async (path) => synthesisLines(await logged("review synthesis", synthesis(path)))],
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
  const payload = await logged(view.leaf, postWrite(view, body));
  void steps.refresh(draft.value);
  return { lines: payload.notes as string[], files: filesOf(payload, view.files) };
}

async function authored(route: string, action: string, done: (payload: Record<string, unknown>) => string, field?: { name: string; label: string; required: boolean }) {
  const result = await confirmThen(route, { draft: draft.value }, { action, field });
  if (result === null) return null;
  void steps.refresh(draft.value);
  return authoredShown(result, done(result.payload));
}

const AUTHORED: Partial<Record<ActionId, () => ReturnType<typeof authored>>> = {
  snapshot: () => authored("/api/draft/dossier/snapshot", "Take snapshot", (payload) => `Snapshot ${String(payload.label)} taken.`, { name: "label", label: "Label", required: true }),
  "outline-from-draft": () => authored("/api/draft/dossier/skeleton", "Write the outline", (payload) => `Wrote ${String(payload.outline)}.`),
  references: () => authored("/api/draft/references", "Write the references", (payload) => `Wrote ${(payload.citekeys as string[]).length} references.`),
};
const TITLES: Partial<Record<ActionId, string>> = { snapshot: "Snapshot", "outline-from-draft": "Outline from draft", references: "References" };

function run(id: ActionId): void {
  if (id === "status") void steps.refresh(draft.value, true);
  else if (id === "edit") choose("edit");
  else if (id === "show-agenda") agendaOpen.value = true;
  else if (AUTHORED[id]) void reads.write(id, TITLES[id]!, AUTHORED[id]);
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
        <StepsSide :load="load" :entry="entry" :stage="stage" :selected="selected" :busy="reads.busy" @select="select" @run="run" />
      </PaneSection>
    </template>
    <template #narrow>
      <PaneSection pane="rail" title="Steps">
        <StepsSide :load="load" :entry="entry" :stage="stage" :selected="selected" :busy="reads.busy" @select="select" @run="run" />
      </PaneSection>
    </template>
    <template #strip>
      <StepsIcons :entry="entry" @open="openRail" />
    </template>
    <template #flex>
      <PaneSection pane="step" :title="title" lead>
        <p v-if="entry && !entry.known" class="py-2">{{ entry.reason }}</p>
        <DraftDocument ref="shown" :draft="draft" :mode="mode" @mode="choose" @saved="steps.refresh(draft)">
          <template #toolbar="{ fits }">
            <DraftToolbar :draft="draft" :mode="mode" :fits="fits" :entry="entry" @mode="choose" @changed="steps.refresh(draft)" />
          </template>
        </DraftDocument>
      </PaneSection>
    </template>
  </ScreenLayout>
  <ResultSheet v-model:open="reads.open.value" :result="reads.result.value" />
  <ResultSheet v-model:open="agendaOpen" :result="{ title: 'Agenda', lines: [], problem: null }">
    <AgendaList :agenda="entry?.agenda ?? null" :draft="draft" @accepted="steps.refresh(draft)" />
  </ResultSheet>
</template>
