<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, ref, watch } from "vue";

import type { SourceCard } from "@/api/generated/review/sources";
import { supportSays } from "@/cards/sources/labels";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { usePaperStore } from "@/stores/paper";

import { locate } from "./locate";
import type Reader from "./PaperReader.vue";

// The Corpus page's own chunk, shared rather than copied into this one.
const PaperReader = defineAsyncComponent(() => import("./PaperReader.vue"));

// `other`: open on the passage support scored, which differs from the one provenance matched.
const props = defineProps<{ card: SourceCard; other?: boolean }>();
const emit = defineEmits<{ close: [] }>();
const paper = usePaperStore();
const citekey = props.card.citekey;
const reader = ref<InstanceType<typeof Reader> | null>(null);
const scored = ref(props.other === true);
const support = computed(() => props.card.support);
const passage = computed(() => (scored.value ? support.value!.passage : props.card.passage));
// No passage, a whole page or an unreadable source: nothing to find, so the whole paper from its start.
const digest = computed(() => (props.card.note === null ? (passage.value?.digest ?? null) : null));
const whole = ref(digest.value === null);
// Undefined while it is being looked for; null when the paper no longer holds it.
const found = ref<number | null | undefined>(undefined);
const before = ref(0);
const after = ref(0);
const payload = computed(() => paper.entries[citekey]?.payload ?? null);

// What the Corpus page's reader holds for this paper is set aside while the overlay is open, and given back on close.
const kept = { selected: paper.selected[citekey], top: paper.scrollTop[citekey], short: paper.showShort[citekey], revealed: paper.revealed[citekey] };
function restore<T>(held: Record<string, T>, value: T | undefined): void {
  if (value === undefined) delete held[citekey];
  else held[citekey] = value;
}
restore(paper.selected, undefined);
restore(paper.showShort, undefined);
restore(paper.revealed, undefined);
paper.remember(citekey, 0);

// Only the latest look is kept: a paper loaded again while one is digested replaces its answer.
let asked = 0;
watch(
  [payload, digest],
  async ([loaded, wanted]) => {
    const mine = ++asked;
    found.value = undefined;
    if (!loaded || wanted === null) return;
    const at = await locate(loaded.passages, wanted, passage.value!.index);
    if (mine !== asked) return;
    before.value = 0;
    after.value = 0;
    found.value = at;
    if (at !== null) paper.select(citekey, at);
  },
  { immediate: true },
);
onBeforeUnmount(() => {
  asked++;
  restore(paper.selected, kept.selected);
  restore(paper.scrollTop, kept.top);
  restore(paper.showShort, kept.short);
  restore(paper.revealed, kept.revealed);
});

const at = computed(() => (whole.value || found.value === undefined ? null : found.value));
// Clamped to the paper, whatever a reload left of it.
function around(index: number): number[] {
  const first = Math.max(0, index - before.value);
  const last = Math.min(payload.value!.passages.length - 1, index + after.value);
  return Array.from({ length: last - first + 1 }, (_, step) => first + step);
}
const only = computed(() => (whole.value ? null : at.value === null ? [] : around(at.value)));
const more = computed(() => ({ before: at.value !== null && at.value - before.value > 0, after: at.value !== null && at.value + after.value < payload.value!.passages.length - 1 }));
const score = (value: number | null) => value!.toFixed(2);
const header = computed(() => {
  const page = `p. ${passage.value!.page}`;
  if (scored.value) return `${page} · the passage support scored · entailment ${score(support.value!.score)}`;
  const parts = [page, "matched passage"];
  if (props.card.band) parts.push(`wording: ${props.card.band}`);
  if (support.value?.same_passage && !support.value.stale) parts.push(`entailment ${score(support.value.score)}`);
  return parts.join(" · ");
});
const marked = computed(() => (found.value === undefined || found.value === null ? null : { index: found.value, header: header.value }));
const note = computed(() => (scored.value || !support.value || support.value.same_passage ? null : supportSays(support.value)));
const title = computed(() => [citekey, payload.value?.title, digest.value === null ? null : `p. ${passage.value!.page}`].filter(Boolean).join(" · "));

function showScored(): void {
  scored.value = true;
  whole.value = false;
  before.value = 0;
  after.value = 0;
}

async function openWhole(): Promise<void> {
  whole.value = true;
  await nextTick();
  reader.value?.scrollToPassage(found.value ?? 0);
}
</script>

<template>
  <Dialog :open="true" @update:open="(open) => open || emit('close')">
    <DialogContent data-source-overlay class="flex h-[85vh] flex-col gap-3 sm:max-w-4xl">
      <DialogHeader class="pe-8">
        <DialogTitle>{{ title }}</DialogTitle>
        <DialogDescription>Cited at line {{ card.line }}: “{{ card.claim }}”</DialogDescription>
      </DialogHeader>
      <p v-if="note" data-support-says class="bg-muted/60 rounded px-1.5 py-1 text-sm">
        {{ note }}
        <button v-if="support!.passage?.digest" type="button" class="underline underline-offset-2" @click="showScored">Open p. {{ support!.passage.page }}</button>
      </p>
      <PaperReader ref="reader" :citekey="citekey" :only="only" :marked="marked" class="min-h-0 flex-1">
        <template #end>
          <Button v-if="!whole" variant="outline" size="sm" @click="openWhole">Open whole paper</Button>
        </template>
        <template v-if="!whole" #before>
          <p v-if="found === undefined" role="status" class="text-sm">Finding the passage…</p>
          <p v-else-if="found === null" role="status" data-gone class="text-sm">The paper was re-parsed; this passage is no longer in it.</p>
          <button v-else-if="more.before" type="button" class="mb-2 w-full shrink-0 rounded-md border border-dashed py-1 text-sm" @click="before++">▲ Show the passage before</button>
        </template>
        <template v-if="!whole" #after>
          <button v-if="more.after" type="button" class="mt-2 w-full shrink-0 rounded-md border border-dashed py-1 text-sm" @click="after++">▼ Show the passage after</button>
        </template>
      </PaperReader>
    </DialogContent>
  </Dialog>
</template>
