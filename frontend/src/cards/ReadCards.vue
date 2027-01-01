<script setup lang="ts">
import { computed, onBeforeUnmount, provide, reactive, ref, shallowRef, watch } from "vue";

import { CITE } from "@/document/cited";
import { useHold } from "@/workspace/hold";

import CardPanel from "./CardPanel.vue";
import { CLOSED } from "./closed";
import SeeCoverage from "./coverage/SeeCoverage.vue";
import { useCoverageType } from "./coverageType";
import { useReaderType } from "./readerType";
import { readSpans } from "./readSpans";
import { useCiteHost } from "./sources/citeHost";
import CitePreview from "./sources/CitePreview.vue";
import { useHidden } from "./sources/hidden";
import SeeSource from "./sources/SeeSource.vue";
import { useSourcesType } from "./sourcesType";
import { useStyleType } from "./styleType";
import type { CardRow, CardType, Claim } from "./types";
import { useUncitedType } from "./uncitedType";
import SeeVerbatim from "./verbatim/SeeVerbatim.vue";
import { useVerbatimType } from "./verbatimType";

export interface ReadText {
  topAt(line: number): number;
  scroller(): HTMLElement;
}

// `expect`: the fingerprint of the text the reader shows, the file on disk; `enabled`: the draft itself is shown.
const props = defineProps<{ draft: string; expect: string; reader: ReadText | null; enabled: boolean }>();
const emit = defineEmits<{ rephrase: [claim: Claim]; outdated: [fingerprint: string] }>();
const reads = ref(1);
const hold = useHold(() => props.draft);
provide(CLOSED, computed(() => hold.why()));
const shown = ref(false);
const { revision, spans, lineOf } = readSpans((claim) => emit("rephrase", claim));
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
const { type: sourcesType, sources } = useSourcesType(source);
// Style's findings point at the source's columns, which rendered text does not have: its chip says where they are.
const types = [sourcesType, useStyleType({ draft: props.draft, findings: [], checked: [], silenced: 0, running: false, editor: null, revision: 0, enabled: false, eager: false, dirty: false, saves: 0, reads: 0 }), useCoverageType(source), useUncitedType(source), useVerbatimType(source), useReaderType(source)] as CardType[];
watch(() => props.expect, () => reads.value++);

function anchor(row: CardRow, type: CardType) {
  const line = lineOf(row, type);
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

const cites = useCiteHost(sources, () => scroller.value);
provide(CITE, cites);
const root = ref<HTMLElement | null>(null);
// The preview is drawn outside the view, and would stay.
useHidden(root, cites.close);
</script>

<template>
  <div ref="root" class="flex h-full min-h-0 flex-col gap-1">
    <CardPanel :draft="draft" view="read" :types="types" :anchor="anchor" :revision="revision" :scroller="scroller" @hidden="shown = !$event">
      <slot />
    </CardPanel>
    <SeeSource />
    <CitePreview :host="cites" />
    <SeeCoverage />
    <SeeVerbatim />
  </div>
</template>
