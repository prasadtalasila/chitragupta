<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { type LocationQueryRaw, useRoute, useRouter } from "vue-router";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { useShortcuts } from "@/composables/useShortcuts";
import { useDraftKey } from "@/composables/useDraftKey";
import { placeOf } from "@/document/focus";
import { notADraft } from "@/lib/draftUrls";
import { storageOf, writeItem } from "@/lib/storage";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import PaneCollapse from "@/shell/PaneCollapse.vue";
import { useSidePane } from "@/shell/useSidePane";
import { useAgentStore } from "@/stores/agent";
import { useHoldsStore } from "@/stores/holds";
import { useLayoutStore } from "@/stores/layout";
import { usePointsStore } from "@/stores/points";
import { useShellStore } from "@/stores/shell";
import { useRenderedStore } from "@/stores/rendered";
import { useStepsStore } from "@/stores/steps";
import { tokensKey, useTokensStore } from "@/stores/tokens";
import { menuTotal } from "@/tokens/format";
import { type Group, mergedOf, prepMarks, stepOf, unwritten } from "@/workspace/catalogue";
import StageChip from "@/workspace/StageChip.vue";
import { useHold, useHoldWatch } from "@/workspace/hold";
import { NEXT } from "@/workspace/next";
import { LAST_DRAFT_KEY, type Mode, modeOf } from "@/workspace/modes";
import { ownTitle } from "@/workspace/ownTitle";
import PrepStrip from "@/workspace/PrepStrip.vue";
import { titleOnly } from "@/workspace/prep";
import StepIcons from "@/workspace/StepIcons.vue";
import StepPalette from "@/workspace/StepPalette.vue";
import StepsSide from "@/workspace/StepsSide.vue";
import StepView from "@/workspace/StepView.vue";
import { useTicks } from "@/workspace/ticks";
import UsageBack from "@/usage/UsageBack.vue";

const route = useRoute();
const router = useRouter();
const steps = useStepsStore();
const rendered = useRenderedStore();
const tokens = useTokensStore();
const shell = useShellStore();
const layout = useLayoutStore();
const sidePane = useSidePane();
const agent = useAgentStore();
const points = usePointsStore();
const shown = ref<InstanceType<typeof StepView> | null>(null);
const advanced = ref(false);
const paletteOpen = ref(false);
const only = ref<Group | null>(null);

// The draft's path, from the dossier list once it names the key: the page never composes one.
const { key, draft } = useDraftKey(async () => undefined);
const load = computed(() => steps.drafts[draft.value]);
const entry = computed(() => load.value?.entry ?? null);
// The core's title once the steps load; the path until then, and the key until the list names it.
const title = computed(() => entry.value?.title ?? (draft.value || key.value));
const step = computed(() => stepOf(typeof route.query.step === "string" ? route.query.step : "") ?? stepOf("content")!);
// The skeleton is there to be edited, so its step opens in Edit.
const asked = computed(() => (step.value.id === "skeleton" && route.query.mode === undefined ? "edit" : modeOf(route.query.mode)));
const holds = useHoldsStore();
const hold = useHold(() => draft.value);
useHoldWatch(() => draft.value, false);
const mode = computed(() => hold.mode(asked.value));
const focus = computed(() => placeOf(route.query));
const written = computed(() => agent.items.filter((item) => (item.kind === "gate" && item.gate.draft === draft.value) || (item.kind === "rollback" && item.rollback.draft === draft.value)).length);
const ticks = useTicks(draft);
const text = ref<string | null>(null);
// Read with the text, so points are never shown as prose while the steps load.
const textStage = ref<StepsEntry["stage"]>(null);
const stage = computed(() => (entry.value ? entry.value.stage : textStage.value));
const bare = computed(() => text.value !== null && titleOnly(text.value));
// The draft's own text shows its title; while the steps load, no heading comes and goes above it.
const awaited = computed(() => (load.value?.state ?? "loading") === "loading");
const titled = computed(() => step.value.id === "content" && !unwritten(stage.value) && (entry.value ? ownTitle(draft.value, entry.value.title) : awaited.value));
const settling = computed(() => (stage.value === "skeleton" ? points.toSettle(draft.value) : 0));
const marks = computed(() => prepMarks(entry.value));
const handed = computed(() => agent.holding === draft.value);
// One guide at a time: a new draft's strip comes first, and a draft the agent holds waits for it.
const guided = computed(() => bare.value || stage.value === "skeleton-planned");
const next = computed(() => (hold.held.value || guided.value ? null : (entry.value?.next ?? null)));
const staleRender = computed(() => rendered.drafts[draft.value]?.files?.stale ?? false);
const tokensShown = computed(() => step.value.id === "tokens" || ticks.ticked.value.includes("tokens"));
const asides = computed(() => ({
  tokens: menuTotal(tokens.answers[tokensKey("session", draft.value)]?.payload),
  ...(settling.value ? { skeleton: `${settling.value} to settle` } : {}),
}));
const side = computed(() => ({ load: load.value, entry: entry.value, ticked: ticks.ticked.value, current: step.value.id, staleRender: staleRender.value, asides: asides.value, next: next.value && NEXT[next.value.rule].step }));

async function loadText(found: string): Promise<void> {
  try {
    const loaded = await holds.read(found);
    if (found === draft.value) [text.value, textStage.value] = [loaded.text, loaded.stage ?? null];
  } catch {
    if (found === draft.value) text.value = null;
  }
}

function refresh(found: string): void {
  void loadText(found);
  void steps.refresh(found);
  void rendered.refresh(found);
  if (tokensShown.value) void tokens.refresh("session", found);
}

// The address asked for while the page is still on its way there: a second change builds on the first.
let going: LocationQueryRaw | null = null;
function setQuery(changes: Record<string, string | undefined>): void {
  const query = { ...(going ?? route.query), ...changes };
  going = query;
  void router.replace({ path: route.path, query }).finally(() => {
    if (going === query) going = null;
  });
}

// A link to a step that is gone. The version it named was for that step's form, which went with it.
watch(
  () => route.query.step,
  (asked) => {
    const merged = typeof asked === "string" ? mergedOf(asked) : null;
    if (merged) setQuery({ against: undefined, version: undefined, ...merged.opens });
    if (asked === "checks" && route.query.check === "figure") setQuery({ step: "figures", check: undefined });
  },
  { immediate: true },
);
watch(draft, (found) => {
  [text.value, textStage.value] = [null, null];
  refresh(found);
  writeItem(storageOf(window, "localStorage"), LAST_DRAFT_KEY, found);
});
// Each answer of the steps follows a change on disk, so the points are read again with it.
watch(entry, (found) => {
  if (found && (found.stage === "skeleton" || found.skeleton)) void points.refresh(draft.value);
});
// A document with no dossier is not a draft: it never keeps the draft screen.
watch(entry, (found) => {
  if (!found?.dossier_missing) return;
  shell.landingNotice = notADraft(draft.value);
  void router.replace("/");
});
// A bound draft follows the agent's edits and a rollback: each gate the agent runs on it, and each rollback, is a refresh.
watch(written, () => {
  refresh(draft.value);
  void shown.value?.reload();
});
watch(tokensShown, (shown) => {
  if (shown) void tokens.refresh("session", draft.value);
});
watch(
  () => shell.corpusDrawerOpen,
  (open) => {
    if (!open) only.value = null;
  },
);

function choose(next: Mode): void {
  if (hold.held.value && next !== "read") return hold.tell(step.value.file);
  setQuery({ mode: next === "read" && step.value.id !== "skeleton" ? undefined : next });
}

// The address leaves Edit too, so the page stays in Read once the draft is taken back.
watch([hold.held, asked], ([held, now]) => held && now !== "read" && choose("read"), { immediate: true });

// On the narrow tier the step's view is the Draft tab, which no `pane` opens, so choosing a step goes there.
function select(id: string, opens: Readonly<Record<string, string>> = {}): void {
  shell.corpusDrawerOpen = false;
  // A line with no citekey was a finding's, shown once.
  const line = focus.value?.key ? {} : { line: undefined };
  // Retrieval lies over the outline where both do not fit, so choosing Outline shows the outline.
  setQuery({ step: id, part: undefined, retrieval: undefined, ...opens, pane: layout.tier === "narrow" ? undefined : (route.query.pane as string | undefined), ...line });
}

function openGroup(group: Group): void {
  if (!sidePane.beside.value) only.value = group;
  void sidePane.open(group);
}

function addStep(id: string): void {
  ticks.set(id, true);
}

function openPalette(): void {
  shell.corpusDrawerOpen = false;
  paletteOpen.value = true;
}

useShortcuts((action) => {
  if (action !== "mode") return false;
  choose(mode.value === "edit" ? "read" : "edit");
  return true;
});
</script>

<template>
  <ScreenLayout screen="draft" side-title="Draft steps">
    <template #side>
      <PaneSection pane="rail" title="Steps">
        <template #end><PaneCollapse pane="rail" class="ms-auto" /></template>
        <StepsSide v-if="draft" v-model:advanced="advanced" v-bind="side" :only="only" @select="select" @tick="addStep" @palette="openPalette" />
      </PaneSection>
    </template>
    <template #narrow>
      <PaneSection pane="rail" title="Steps">
        <StepsSide v-if="draft" v-model:advanced="advanced" v-bind="side" @select="select" @tick="addStep" @palette="openPalette" />
      </PaneSection>
    </template>
    <template #strip>
      <StepIcons :ticked="ticks.ticked.value" :current="step.id" @open="openGroup" />
    </template>
    <template #flex>
      <PaneSection pane="step" :title="step.id === 'content' ? title : `${step.label} · ${title}`" lead :quiet="titled">
        <template #start><UsageBack /></template>
        <template v-if="stage && step.id !== 'skeleton'" #end><StageChip :stage="stage" /></template>
        <PrepStrip v-if="draft" :draft="draft" :marks="marks" :title-only="bare" :bound="handed" :planned="stage === 'skeleton-planned'" @select="select" />
        <StepView v-if="draft && (hold.known.value || asked === 'read')" :key="draft" ref="shown" :step="step" :draft="draft" :entry="entry" :mode="mode" :focus="focus" :stage="stage" :bare="bare" :next="next" @select="select" @mode="choose" @changed="refresh(draft)" />
        <p v-else role="status" class="text-sm">Loading the draft…</p>
      </PaneSection>
    </template>
  </ScreenLayout>
  <StepPalette v-model:open="paletteOpen" :ticked="ticks.ticked.value" @tick="ticks.set" @reset="ticks.reset" />
</template>
