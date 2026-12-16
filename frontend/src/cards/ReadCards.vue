<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, shallowRef, watch } from "vue";

import CardPanel from "./CardPanel.vue";
import SeeCoverage from "./coverage/SeeCoverage.vue";
import { useCoverageType } from "./coverageType";
import SeeSource from "./sources/SeeSource.vue";
import type { Spans } from "./sources/context";
import { useSourcesType } from "./sourcesType";
import { useStyleType } from "./styleType";
import type { CardRow, CardType } from "./types";

export interface ReadText {
  topAt(line: number): number;
  scroller(): HTMLElement;
}

// `expect`: the fingerprint of the text the reader shows, the file on disk; `enabled`: the draft itself is shown.
const props = defineProps<{ draft: string; expect: string; reader: ReadText | null; enabled: boolean }>();
const emit = defineEmits<{ rephrase: [id: string]; outdated: [fingerprint: string] }>();
const revision = ref(0);
const reads = ref(1);
const shown = ref(false);
// Each card's line to place it by: its sentence's first line, or with no span its citation's.
const lines = shallowRef(new Map<string, { line: number; placed: boolean }>());

// Read view shows no unsaved text: a card is edited only when the cards were read from other text than it shows.
const spans: Spans = {
  track(rows) {
    lines.value = new Map(rows.map((row) => [row.id, { line: row.span?.from_line ?? row.line, placed: row.span !== null }]));
    revision.value++;
  },
  unsaved: () => false,
  saved: (id) => !lines.value.get(id)!.placed,
  selectClaim: (id) => emit("rephrase", id),
};
const source = reactive({
  draft: computed(() => props.draft),
  editor: spans,
  revision,
  saves: 0,
  reads,
  enabled: computed(() => props.enabled),
  expect: computed(() => props.expect),
  outdated: (fingerprint: string) => emit("outdated", fingerprint),
  eager: shown,
});
// Style's findings point at the source's columns, which rendered text does not have: its chip says where they are.
const types = [useSourcesType(source), useStyleType({ draft: props.draft, findings: [], editor: null, revision: 0 }), useCoverageType(source)] as CardType[];
watch(() => props.expect, () => reads.value++);

function anchor(row: CardRow, type: CardType) {
  const { line } = type.name === "Coverage" ? { line: row.line } : lines.value.get(row.id)!;
  return { top: props.reader?.topAt(line) ?? 0, at: line };
}

// The rendered text moves under the cards as it draws, wraps or loads a figure: the cards are placed again.
let frame = 0;
const moved = () => {
  cancelAnimationFrame(frame);
  frame = requestAnimationFrame(() => revision.value++);
};
const changes = new MutationObserver(moved);
const resized = window.ResizeObserver ? new ResizeObserver(moved) : null;
// Asked again after each new text is drawn: a TeX reader draws it in a new view.
const scroller = shallowRef<HTMLElement | null>(null);
watch([() => props.reader, () => props.expect], () => (scroller.value = props.reader?.scroller() ?? null), { immediate: true, flush: "post" });
watch(scroller, (element, _, cleanup) => {
  if (!element) return;
  changes.observe(element, { childList: true, subtree: true });
  resized?.observe(element);
  element.addEventListener("load", moved, true);
  cleanup(() => {
    changes.disconnect();
    resized?.disconnect();
    element.removeEventListener("load", moved, true);
  });
});
onBeforeUnmount(() => cancelAnimationFrame(frame));
</script>

<template>
  <div class="flex h-full min-h-0 flex-col gap-1">
    <CardPanel view="read" :types="types" :anchor="anchor" :revision="revision" :scroller="scroller" @hidden="shown = !$event">
      <slot />
    </CardPanel>
    <SeeSource />
    <SeeCoverage />
  </div>
</template>
