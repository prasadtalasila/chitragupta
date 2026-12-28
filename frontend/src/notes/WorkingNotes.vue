<script setup lang="ts">
import { computed, nextTick, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { TAB, TAB_LIST } from "@/components/pageTabs";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { bufferKey, buffers } from "@/editor/buffers";
import { onKept, unsavedFiles } from "@/editor/unsaved";
import RunsView from "@/runs/RunsView.vue";
import { TASK_MARKS } from "@/steps/marks";
import DraftDocument from "@/workspace/DraftDocument.vue";
import DraftToolbar from "@/workspace/DraftToolbar.vue";
import type { Run } from "@/workspace/catalogue";
import type { Mode } from "@/workspace/modes";

import EvidenceTab from "./EvidenceTab.vue";
import SectionsWrite from "./SectionsWrite.vue";

const FILES = [
  { id: "sections", label: "Sections", name: "sections.md" },
  { id: "steering", label: "Steering", name: "steering.md" },
] as const;
const TABS = [FILES[0], { id: "evidence", label: "Evidence", name: null }, FILES[1]] as const;
const FORMS: readonly Run[] = ["GET /api/draft/dossier/sections", "GET /api/draft/dossier/brief"];
const LABELS = { [FORMS[0]!]: "Headings and line numbers", [FORMS[1]!]: "Evidence for chosen papers…" };

// `changed` is a prop, not an emit: Vue drops an emit once the person has left the step, and a write may end after that.
const props = defineProps<{ draft: string; entry: StepsEntry | null; mode: Mode; onChanged?: () => void }>();
const emit = defineEmits<{ mode: [mode: Mode] }>();
const route = useRoute();
const router = useRouter();
const root = ref<InstanceType<typeof Tabs> | null>(null);
const shown = ref<{ reload(): Promise<void>; refresh?(): Promise<void> } | null>(null);
const more = ref(false);
// Raised once a file that was not there is made: the document opened on its absence is opened again.
const made = ref(0);
const unsaved = reactive<Record<string, boolean>>(Object.fromEntries(FILES.map(({ name }) => [name, buffers.has(bufferKey(props.draft, name))])));
onKept(() => {
  const found = unsavedFiles(props.draft);
  for (const { name } of FILES) unsaved[name] = found.includes(name);
});
const tab = computed(() => TABS.find(({ id }) => id === route.query.tab)?.id ?? "sections");
const section = computed({
  get: () => (typeof route.query.part === "string" ? route.query.part : ""),
  set: (part) => void router.replace({ query: { ...route.query, part: part || undefined } }),
});
const map = computed(() => {
  const task = props.entry?.stages.find((stage) => stage.id === "draft")?.tasks.find((found) => found.id === "map");
  return task ? TASK_MARKS[task.state] : null;
});

function choose(next: string | number): void {
  void router.replace({ query: { ...route.query, tab: next === "sections" ? undefined : String(next) } });
}

// The button that was pressed goes with its tab.
async function toSections(): Promise<void> {
  choose("sections");
  await nextTick();
  (root.value!.$el as HTMLElement).querySelector<HTMLElement>("[role=tab]")!.focus();
}

async function wrote(there: boolean): Promise<void> {
  if (there) await shown.value?.refresh?.();
  else made.value += 1;
  props.onChanged?.();
}

// A ref inside v-for would be a list, and one tab is drawn at a time.
function keep(found: unknown): void {
  shown.value = found as typeof shown.value;
}

defineExpose({ reload: () => shown.value?.reload() });
</script>

<template>
  <Tabs ref="root" data-working-notes activation-mode="manual" :model-value="tab" class="min-h-0 flex-1 gap-3 text-sm" @update:model-value="choose">
    <TabsList aria-label="Working notes" :class="TAB_LIST">
      <TabsTrigger v-for="each in TABS" :key="each.id" :value="each.id" :class="TAB">
        {{ each.label }}<template v-if="each.id === 'sections' && map">&nbsp;<span aria-hidden="true">{{ map.icon }}</span><span class="sr-only">, {{ map.words }}</span></template>
        <span v-if="each.name && unsaved[each.name]" class="text-muted-foreground text-xs font-normal">· unsaved</span>
      </TabsTrigger>
    </TabsList>
    <TabsContent v-for="{ id, name } in FILES" :key="id" :value="id" class="flex min-h-0 flex-1 flex-col">
      <DraftDocument :key="made" :ref="keep" :draft="draft" :name="name" :mode="mode" class="min-h-0 flex-1" @mode="emit('mode', $event)" @saved="onChanged?.()" @dirty="unsaved[name] = $event">
        <template #toolbar="{ fits, dirty, expect, editInView }">
          <DraftToolbar :draft="draft" :name="name" :mode="mode" :fits="fits" :entry="entry" :expect="expect" :edit-in-view="editInView" :dirty="dirty" @mode="emit('mode', $event)" @changed="onChanged?.()" />
          <SectionsWrite v-if="id === 'sections'" :draft="draft" :there="expect !== ''" :dirty="dirty" @wrote="wrote(expect !== '')" />
        </template>
      </DraftDocument>
    </TabsContent>
    <TabsContent value="evidence" class="flex min-h-0 flex-1 flex-col">
      <EvidenceTab ref="shown" v-model:section="section" :draft="draft" @sections="toSections" />
    </TabsContent>
    <details data-notes-more class="shrink-0" @toggle="more = ($event.target as HTMLDetailsElement).open">
      <summary class="text-muted-foreground w-fit cursor-pointer">More</summary>
      <RunsView v-if="more" class="mt-2" ask-first :runs="FORMS" :labels="LABELS" :fixed="{ draft }" title="Working notes" />
    </details>
  </Tabs>
</template>
