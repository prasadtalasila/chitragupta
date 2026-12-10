<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { RouterLink } from "vue-router";

import { Button } from "@/components/ui/button";
import { draftUrl, keyOf } from "@/lib/draftUrls";
import { plural } from "@/paper/labels";
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { useLandingStore } from "@/stores/landing";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";
import DraftDocument from "@/workspace/DraftDocument.vue";
import { type Mode, NEEDS_WIDTH } from "@/workspace/modes";

import DiscardOutline from "./DiscardOutline.vue";
import type { Outline } from "./useOutline";

type View = "sections" | Mode;

// `half`: the outline has half the pane, too little for its own Side by side.
const props = defineProps<{ outline: Outline; half?: boolean }>();
const ledger = useLedgerTitlesStore();
const landing = useLandingStore();
const view = ref<View>("sections");
const mode = ref<Mode>("read");
const opened = ref(false);
const shown = ref<InstanceType<typeof DraftDocument> | null>(null);

const draft = computed(() => props.outline.draft.value);
const payload = computed(() => props.outline.payload.value);
const key = ref<string | null>(null);
const VIEWS: readonly [View, string][] = [["sections", "Sections"], ["split", "⫼ Side by side"], ["read", "Read"], ["edit", "Edit"]];

function show(next: View): void {
  view.value = next;
  if (next === "sections") return;
  mode.value = next;
  opened.value = true;
}

function outside(citekey: string): boolean {
  return ledger.keys !== null && !ledger.keys.has(citekey);
}

onMounted(() => void ledger.load());
watch(
  draft,
  async (found) => {
    key.value = found ? await landing.lookup((entries) => keyOf(found, entries)) : null;
  },
  { immediate: true },
);
watch(draft, () => {
  view.value = "sections";
  opened.value = false;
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
          <Button v-else size="sm" :variant="view === value ? 'default' : 'outline'" :aria-pressed="view === value" :data-outline-view="value" @click="show(value)">{{ label }}</Button>
        </template>
      </div>
    </div>
    <p v-if="!draft" class="text-muted-foreground text-sm">Choose a draft to see its outline.</p>
    <p v-else-if="outline.problem.value" role="alert" class="text-sm">{{ outline.problem.value }}</p>
    <div v-else-if="outline.absent.value" data-outline-absent class="flex flex-col items-start gap-2 text-sm">
      <p>This draft has no outline.md yet.</p>
      <Button v-if="key" as-child size="sm"><RouterLink :to="{ path: draftUrl(key), query: { step: 'skeleton' } }">Write the outline in Prepare › Skeleton</RouterLink></Button>
    </div>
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
            <button
              type="button"
              data-section
              :aria-current="found.heading === outline.section.value || undefined"
              class="focus-visible:ring-ring flex w-full items-baseline gap-2 rounded-sm text-start outline-none focus-visible:ring-2"
              @click="outline.setSection(found.heading)"
            >
              <span class="font-semibold">{{ found.heading }}</span>
              <span class="text-muted-foreground ms-auto shrink-0 text-xs">{{ plural(found.picks.length, "pick") }}</span>
            </button>
            <p v-if="found.brief" class="text-muted-foreground mt-1">{{ found.brief }}</p>
            <ul v-if="found.claims.length" aria-label="Claims" class="mt-1 list-disc ps-5">
              <li v-for="claim in found.claims" :key="claim">{{ claim }}</li>
            </ul>
            <p v-if="found.queries.length" class="text-muted-foreground mt-1 text-xs">Queries: {{ found.queries.join("; ") }}</p>
            <ul v-if="found.picks.length" aria-label="Picks" class="mt-1 flex flex-col gap-1">
              <li v-for="each in found.picks" :key="`${each.citekey} ${each.page} ${each.span}`" data-pick-entry class="text-xs">
                <code>{{ each.citekey }}</code>, p. {{ each.page ?? "?" }}: {{ each.span }}
                <span v-if="outside(each.citekey)" data-not-in-ledger class="text-destructive font-semibold">Not in the ledger</span>
              </li>
            </ul>
            <p v-if="found.heading === outline.section.value" class="text-primary mt-1 text-xs">Picks land in this section.</p>
          </li>
        </ol>
      </template>
    </div>
    <DraftDocument
      v-if="opened && draft"
      v-show="view !== 'sections'"
      ref="shown"
      :draft="draft"
      name="outline.md"
      :mode="mode"
      class="min-h-0 flex-1"
      @mode="show"
      @saved="outline.reload()"
      @dirty="outline.setDirty"
    />
  </section>
</template>
