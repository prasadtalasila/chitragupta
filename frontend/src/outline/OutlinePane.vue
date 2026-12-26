<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, ref, watch } from "vue";

import ToggleButton from "@/components/ToggleButton.vue";
import { plural } from "@/paper/labels";
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";
import { usePointsStore } from "@/stores/points";
import DraftDocument from "@/workspace/DraftDocument.vue";
import { type Mode, NEEDS_WIDTH } from "@/workspace/modes";

import DiscardOutline from "./DiscardOutline.vue";
import { missing, NOT_IN_LEDGER, OUTLINE_MD } from "./folds";
import type { Outline } from "./useOutline";

// Loaded when they are needed, to keep them out of the initial JS.
const HeadingDiffers = defineAsyncComponent(() => import("./HeadingDiffers.vue"));
const OutlineAbsent = defineAsyncComponent(() => import("./OutlineAbsent.vue"));

type View = "sections" | Mode;

// `half`: the outline has half the pane, too little for its own Side by side.
const props = defineProps<{ outline: Outline; half?: boolean }>();
const ledger = useLedgerTitlesStore();
const store = usePointsStore();
const view = ref<View>("sections");
const mode = ref<Mode>("read");
const opened = ref(false);
// The sections whose picks are shown, by heading.
const unfolded = ref(new Set<string>());
const shown = ref<InstanceType<typeof DraftDocument> | null>(null);

const draft = computed(() => props.outline.draft.value);
const payload = computed(() => props.outline.payload.value);
const differs = computed(() => new Map(store.of(draft.value!).points?.heading_mismatches.map((found) => [found.outline, found])));
const VIEWS: readonly [View, string][] = [["sections", "Sections"], ["split", "⫼ Side by side"], ["read", "Read"], ["edit", "Edit"]];

// By touch from Read, Edit opens at the first line in view; hidden, Read has none.
function press(next: View, event: MouseEvent): void {
  if (next === "edit" && view.value === "read") shown.value!.editInView(event);
  show(next);
}

function show(next: View): void {
  view.value = next;
  if (next === "sections") return;
  mode.value = next;
  opened.value = true;
}

function absent(picks: readonly { citekey: string }[]): number {
  return missing(picks.map(({ citekey }) => citekey), ledger.keys);
}

function fold(heading: string): void {
  if (!unfolded.value.delete(heading)) unfolded.value.add(heading);
}

onMounted(() => void ledger.load());
watch(draft, () => {
  view.value = "sections";
  opened.value = false;
  unfolded.value.clear();
});
// A pick or a query wrote the file, which both allow only with no unsaved edits: an open copy loads it again.
watch(
  () => props.outline.written.value,
  () => void shown.value?.reload(),
);
watch(
  () => props.outline.discarded.value,
  () => void shown.value?.drop(),
);
</script>

<template>
  <section aria-labelledby="outline-title" data-outline class="flex h-full min-h-0 flex-col gap-2">
    <div class="flex shrink-0 flex-wrap items-center gap-2">
      <h3 id="outline-title" class="text-sm font-semibold">Outline</h3>
      <div v-if="draft && !outline.absent.value" role="group" aria-label="Show the outline as" class="ms-auto flex flex-wrap gap-1">
        <template v-for="[value, label] in VIEWS" :key="value">
          <UnavailableButton v-if="value === 'split' && half" :why="NEEDS_WIDTH" :data-outline-view="value">{{ label }}</UnavailableButton>
          <ToggleButton v-else :pressed="view === value" :data-outline-view="value" @click="press(value, $event)">{{ label }}</ToggleButton>
        </template>
      </div>
    </div>
    <p v-if="!draft" class="text-muted-foreground text-sm">Choose a draft to see its outline.</p>
    <p v-else-if="outline.problem.value" role="alert" class="text-sm">{{ outline.problem.value }}</p>
    <OutlineAbsent v-else-if="outline.absent.value" :outline="outline" />
    <p v-else-if="!payload" role="status" class="text-sm">Loading the outline…</p>
    <div v-show="payload && view === 'sections'" class="min-h-0 flex-1 overflow-y-auto" data-outline-body>
      <template v-if="payload">
        <DiscardOutline :outline="outline" class="mb-2" />
        <section v-if="payload.problems.length" aria-labelledby="outline-problems" data-outline-problems class="mb-3 rounded-md border p-2 text-sm">
          <h4 id="outline-problems" class="font-semibold">Problems in outline.md</h4>
          <ul class="list-disc ps-5">
            <li v-for="found in payload.problems" :key="`${found.heading}: ${found.problem}`">{{ found.heading ? `${found.heading}: ` : "" }}{{ found.problem }}</li>
          </ul>
        </section>
        <p v-if="!payload.sections.length" class="text-sm">The outline has no sections.</p>
        <ol aria-label="Sections" class="flex flex-col gap-2">
          <li
            v-for="found in payload.sections"
            :key="found.heading"
            data-outline-section
            class="rounded-md border p-2 text-sm"
            :class="found.heading === outline.section.value && 'border-primary ring-primary ring-1'"
          >
            <div class="flex items-start gap-2">
              <button
                type="button"
                data-section
                :aria-current="found.heading === outline.section.value || undefined"
                class="focus-visible:ring-ring min-w-0 flex-1 rounded-sm text-start font-semibold outline-none focus-visible:ring-2"
                @click="outline.setSection(found.heading)"
              >
                {{ found.heading }}
              </button>
              <button
                v-if="found.picks.length"
                type="button"
                data-picks-fold
                :aria-expanded="unfolded.has(found.heading)"
                class="bg-background hover:border-foreground focus-visible:ring-ring shrink-0 rounded-md border px-2 py-0.5 text-xs outline-none focus-visible:ring-2"
                @click="fold(found.heading)"
              >
                {{ plural(found.picks.length, "pick") }}<strong v-if="absent(found.picks)" class="text-destructive font-semibold"> · {{ absent(found.picks) }} not parsed in your corpus</strong>
                <span aria-hidden="true" class="ms-1">{{ unfolded.has(found.heading) ? "▾" : "▸" }}</span>
              </button>
              <span v-else class="text-muted-foreground shrink-0 text-xs">0 picks</span>
            </div>
            <p v-if="found.brief" class="text-muted-foreground mt-1">{{ found.brief }}</p>
            <ul v-if="found.claims.length" aria-label="Claims" class="mt-1 list-disc ps-5">
              <li v-for="claim in found.claims" :key="claim">{{ claim }}</li>
            </ul>
            <p v-if="found.queries.length" class="text-muted-foreground mt-1 text-xs">Queries: {{ found.queries.join("; ") }}</p>
            <ul v-if="found.picks.length" v-show="unfolded.has(found.heading)" aria-label="Picks" class="mt-1 flex flex-col gap-1">
              <li v-for="each in found.picks" :key="`${each.citekey} ${each.page} ${each.span}`" data-pick-entry class="text-xs">
                <code>{{ each.citekey }}</code><span v-if="absent([each])" data-not-in-ledger class="text-destructive mx-1 rounded-md border border-current px-1 font-semibold">{{ NOT_IN_LEDGER }}</span>, p. {{ each.page ?? "?" }}: {{ each.span }}
              </li>
            </ul>
            <p v-if="found.heading === outline.section.value" class="text-primary mt-1 text-xs">Picks land in this section.</p>
            <HeadingDiffers v-if="differs.has(found.heading)" :outline="outline" :section="found" :mismatch="differs.get(found.heading)!" />
          </li>
        </ol>
      </template>
    </div>
    <DraftDocument
      v-if="opened && draft"
      v-show="view !== 'sections'"
      ref="shown"
      :draft="draft"
      :name="OUTLINE_MD"
      :mode="mode"
      class="min-h-0 flex-1"
      @mode="show"
      @saved="outline.reload()"
      @dirty="outline.setDirty"
    />
  </section>
</template>
