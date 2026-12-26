<script setup lang="ts">
import { computed, inject, onBeforeUnmount, onMounted, ref, watch } from "vue";

import { cspNonce } from "@/lib/nonce";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";

import { onWords } from "./chosenBlock";
import { CITE, citeListeners } from "./cited";
import type { ReadContext } from "./render";
import { citedLines, createTexView, type TexView } from "./tex";

const props = defineProps<{ text: string; unknown: readonly string[]; marked?: string; chosen?: number | null }>();
const emit = defineEmits<{ edit: [line: number]; chosen: [line: number | null]; scrolled: [] }>();
const ledger = useLedgerTitlesStore();
const host = ref<HTMLElement | null>(null);
let view: TexView | null = null;
const citeHost = inject(CITE, null);
const cites = citeListeners(citeHost, host, (x, y) => view!.keyAt(x, y));

const context = computed<ReadContext>(() => ({ titles: ledger.titles, unknown: new Set(props.unknown), figures: {}, marked: props.marked, untitled: citeHost?.active }));

function mount(): void {
  view?.destroy();
  view = createTexView(host.value!, props.text, context.value, cspNonce(document));
  view.scroller.addEventListener("scroll", () => emit("scrolled"));
}

// The view shows the source, so its blocks are the file's own lines.
function onClick(event: MouseEvent): void {
  const line = (event.target as Element).closest<HTMLElement>(".cm-line");
  const chosen = line?.textContent!.trim() && onWords(event, host.value!) && !view!.keyAt(event.clientX, event.clientY);
  emit("chosen", chosen ? view!.lineOf(line!) : null);
}

// The keyboard's way in: Edit at the first line in view.
function onKeydown(event: KeyboardEvent): void {
  if (event.key !== "Enter" || !(event.target as Element).classList.contains("cm-content")) return;
  event.preventDefault();
  emit("edit", view!.topLine());
}

watch(() => props.text, mount);
watch(context, (next) => view!.setContext(next));
watch(() => props.chosen, (line) => view!.choose(line ?? null));
onMounted(() => {
  mount();
  void ledger.load();
});
onBeforeUnmount(() => view?.destroy());
// CodeMirror draws only the lines in view, so the key's lines come from the text, not from its chips.
function target(line: number | null, key: string): void {
  view!.scrollToLine(line ?? citedLines(props.text, key)[0] ?? 1);
}

defineExpose({
  topLine: () => view!.topLine(),
  scrollToLine: (line: number) => view!.scrollToLine(line),
  citedLines: (key: string) => citedLines(props.text, key),
  target,
  topAt: (line: number) => view!.topAt(line),
  scroller: () => view!.scroller,
});
</script>

<template>
  <div ref="host" data-read data-tex-read class="h-full overflow-hidden" @click="onClick" @keydown="onKeydown" :data-cites="citeHost?.active || undefined" v-on="cites" />
</template>
