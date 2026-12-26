<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";

import BarRow from "./BarRow.vue";
import type { BarTool } from "./barTools";
import { blocksOf, type Lines, type Picked, readLines, splitLines, touched } from "./where";

// Shown for a non-empty selection in the draft panel, and never changes it: the blocks it touches are worked out
// again when a button is clicked, and pressing one keeps the selection and the focus where they were. For a selection
// in the editor the slot draws the row, with Copy and Move among its own. `alone`: neither is offered, as for a LaTeX
// draft.
const props = defineProps<{ root: HTMLElement | null; text: string; editLines: Lines | null; pickEdit: () => Lines | null; blocked: string | null; moveBlocked: string | null; narrow: boolean; alone?: boolean }>();
const emit = defineEmits<{ carry: [picked: Picked, move: boolean]; leave: [] }>();
const read = ref<{ lines: Lines; top: number } | null>(null);

const count = computed(() => splitLines(props.text).length);

function readSelection(): { lines: Lines; range: Range } | null {
  const selection = document.getSelection();
  if (!props.root || !selection?.rangeCount || selection.isCollapsed) return null;
  const range = selection.getRangeAt(0);
  const lines = readLines(props.root, range, count.value);
  return lines ? { lines, range } : null;
}

function onChange(): void {
  const found = readSelection();
  const host = props.root?.closest("[data-document]");
  read.value = found && host ? { lines: found.lines, top: found.range.getBoundingClientRect().bottom - host.getBoundingClientRect().top + 8 } : null;
}

onMounted(() => document.addEventListener("selectionchange", onChange));
onBeforeUnmount(() => document.removeEventListener("selectionchange", onChange));

const lines = computed(() => read.value?.lines ?? props.editLines);

// Buttons come and go in an open bar by themselves: the agent becomes busy, a list is read again. A pointer's click
// within this time of it was aimed at what stood there before. A new selection is the person's own doing.
const SETTLING_MS = 500;
const bar = ref<HTMLElement | null>(null);
let shifted = -Infinity;
let reselected = false;
// Said until the next click.
const ignored = ref(false);
watch(
  lines,
  () => {
    reselected = true;
    void nextTick(() => (reselected = false));
  },
  { flush: "sync" },
);
const shifts = new MutationObserver((changes) => {
  const moved = changes.some((change) => [...change.addedNodes, ...change.removedNodes].some((node) => node instanceof Element));
  if (moved && !reselected) shifted = performance.now();
});
watch(bar, (found) => {
  shifts.disconnect();
  ignored.value = false;
  // Its row is measured before the first paint, which no one can aim at.
  if (found) requestAnimationFrame(() => found.isConnected && shifts.observe(found, { childList: true, subtree: true }));
});
onBeforeUnmount(() => shifts.disconnect());

// The keyboard's clicks have no `detail`, and go to the button that has the focus wherever it stands.
function onClick(event: MouseEvent): void {
  ignored.value = !read.value && event.detail > 0 && performance.now() - shifted < SETTLING_MS;
  if (ignored.value) event.stopPropagation();
}

const label = computed(() => {
  const { blocks, figures } = touched(props.text, lines.value!);
  const named = [`${blocks} ${blocks === 1 ? "block" : "blocks"}`, ...(figures ? [`${figures} ${figures === 1 ? "figure" : "figures"}`] : [])];
  return `${named.join(", ")} selected`;
});
const pinned = computed(() => props.narrow || !read.value);

function carry(move: boolean): void {
  const found = readSelection()?.lines ?? props.pickEdit();
  if (found) emit("carry", blocksOf(found), move);
}

const tools = computed<BarTool[]>(() => {
  if (props.alone) return [];
  const tool = (move: boolean, why: string | null): BarTool => ({
    id: move ? "move" : "copy",
    group: "carry",
    label: move ? "Move to…" : "Copy to…",
    disabled: why !== null,
    title: why ?? undefined,
    said: why === null ? undefined : "carry-unavailable",
    attrs: { [move ? "data-carry-move" : "data-carry-copy"]: "" },
    run: () => carry(move),
  });
  return [tool(false, props.blocked), tool(true, props.blocked ?? props.moveBlocked)];
});

// Back to the editor, whose selection opened the bar: Shift+Tab alone would go through every card between them.
function onKeydown(event: KeyboardEvent): void {
  if (read.value) return;
  const first = (event.currentTarget as Element).querySelector("button:enabled");
  if (event.key !== "Escape" && !(event.key === "Tab" && event.shiftKey && event.target === first)) return;
  event.preventDefault();
  emit("leave");
}
</script>

<template>
  <div
    v-if="lines"
    ref="bar"
    data-selection-bar
    role="toolbar"
    aria-label="Selection"
    :class="['bg-foreground text-background absolute z-10 flex flex-col items-center gap-1.5 rounded-md px-3 py-1.5 text-sm shadow-md [&_button]:focus-visible:outline-background!', pinned ? 'inset-x-2 bottom-2' : 'left-4']"
    :style="pinned ? undefined : { top: `${read!.top}px` }"
    @mousedown.prevent
    @click.capture="onClick"
    @keydown="onKeydown"
  >
    <span data-ignored role="status" class="text-xs empty:hidden">{{ ignored ? "The bar just changed. Press again." : "" }}</span>
    <span v-if="!alone && (blocked ?? moveBlocked)" id="carry-unavailable" class="text-xs opacity-80">{{ blocked ?? `Move: ${moveBlocked}` }}</span>
    <slot v-if="!read" :tools="tools" :blocks="alone ? null : label"><BarRow :tools="tools" :pinned="pinned" :blocks="label" /></slot>
    <BarRow v-else :tools="tools" :pinned="pinned" :blocks="label" />
  </div>
</template>
