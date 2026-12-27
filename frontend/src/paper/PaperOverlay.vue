<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, ref, watch } from "vue";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { usePaperStore } from "@/stores/paper";

import { locate } from "./locate";
import type Reader from "./PaperReader.vue";

// The Corpus page's own chunk, shared rather than copied into this one.
const PaperReader = defineAsyncComponent(() => import("./PaperReader.vue"));

export interface OverlayPassage {
  page: number | null;
  index: number | null;
  digest: string | null;
}

// `passage`: the one to open on, found by digest; with a page and no digest, the whole paper at that page's first
// passage; null opens the whole paper from its start, and `reason` says why.
const props = defineProps<{ citekey: string; passage: OverlayPassage | null; description: string; marker: string; reason?: string }>();
const emit = defineEmits<{ close: [] }>();
const paper = usePaperStore();
const citekey = props.citekey;
const reader = ref<InstanceType<typeof Reader> | null>(null);
const digest = computed(() => props.passage?.digest ?? null);
const page = computed(() => (digest.value === null ? (props.passage?.page ?? null) : null));
const whole = ref(digest.value === null);
// Undefined while it is being looked for; null when the paper no longer holds it.
const found = ref<number | null | undefined>(undefined);
const before = ref(0);
const after = ref(0);
const payload = computed(() => paper.entries[citekey]?.payload ?? null);

// What the Corpus page's reader holds for this paper is set aside while the overlay is open, and given back on close.
const kept = { selected: paper.selected[citekey], top: paper.scrollTop[citekey], place: paper.place[citekey], short: paper.showShort[citekey], revealed: paper.revealed[citekey] };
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
  [payload, digest, page],
  async ([loaded, wanted, on], previous) => {
    const mine = ++asked;
    found.value = undefined;
    if (previous && wanted !== previous[1]) {
      whole.value = wanted === null;
      before.value = 0;
      after.value = 0;
    }
    if (!loaded) return;
    if (wanted === null) {
      const first = on === null ? -1 : loaded.passages.findIndex((passage) => passage.page === on);
      found.value = first === -1 ? null : first;
      if (first !== -1) paper.select(citekey, first);
      return;
    }
    const at = await locate(loaded.passages, wanted, props.passage!.index);
    if (mine !== asked) return;
    before.value = 0;
    after.value = 0;
    found.value = at;
    if (at !== null) paper.select(citekey, at);
  },
  { immediate: true },
);

watch(
  [reader, found],
  async () => {
    // The feed takes its scrolling element only after this flush, and drops a scroll asked for before.
    await nextTick();
    if (page.value !== null && typeof found.value === "number") reader.value?.scrollToPassage(found.value, "start");
  },
  { flush: "post" },
);
onBeforeUnmount(() => {
  asked++;
  restore(paper.selected, kept.selected);
  restore(paper.scrollTop, kept.top);
  restore(paper.place, kept.place);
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
const marked = computed(() => (found.value === undefined || found.value === null ? null : { index: found.value, header: props.marker, page: page.value !== null }));
const says = computed(() => {
  if (!payload.value?.passages.length) return null;
  return page.value !== null && found.value === null ? `This paper no longer has a page ${page.value}.` : props.reason;
});
const title = computed(() => [citekey, payload.value?.title, digest.value === null ? null : `p. ${props.passage!.page}`].filter(Boolean).join(" · "));

// The first control drawn is a write's while the paper loads: Enter pressed again would record it unread.
function atTitle(event: Event): void {
  event.preventDefault();
  (event.target as HTMLElement).querySelector("h2")!.focus();
}

async function openWhole(): Promise<void> {
  whole.value = true;
  await nextTick();
  reader.value?.scrollToPassage(found.value ?? 0);
}
</script>

<template>
  <Dialog :open="true" @update:open="(open) => open || emit('close')">
    <DialogContent data-source-overlay class="flex h-[85vh] flex-col gap-3 sm:max-w-4xl" @open-auto-focus="atTitle">
      <DialogHeader class="pe-8">
        <DialogTitle tabindex="-1">{{ title }}</DialogTitle>
        <DialogDescription>{{ description }}</DialogDescription>
      </DialogHeader>
      <slot name="note" />
      <p v-if="says" role="status" data-reason-says class="bg-muted/60 rounded px-1.5 py-1 text-sm">{{ says }}</p>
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
      <div v-if="$slots.footer" data-overlay-footer class="flex flex-col gap-2">
        <slot name="footer" />
      </div>
    </DialogContent>
  </Dialog>
</template>
