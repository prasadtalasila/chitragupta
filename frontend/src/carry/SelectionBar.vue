<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";

import { Button } from "@/components/ui/button";

import { blocksOf, type Lines, type Picked, readLines, splitLines, touched } from "./where";

// Shown for a non-empty selection in the draft panel, and never changes it: the blocks it touches are worked out
// again when a button is clicked, and pressing one keeps the selection and the focus where they were. The slot stands
// first for a selection in the editor. `alone`: nothing else is offered, as for a LaTeX draft.
// `rewrites`: the slot holds the rewrite actions.
const props = defineProps<{ root: HTMLElement | null; text: string; editLines: Lines | null; pickEdit: () => Lines | null; blocked: string | null; moveBlocked: string | null; narrow: boolean; alone?: boolean; rewrites?: boolean }>();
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
  if (found) shifts.observe(found, { childList: true, subtree: true });
});
onBeforeUnmount(() => shifts.disconnect());

// The keyboard's clicks have no `detail`, and go to the button that has the focus wherever it stands.
function onClick(event: MouseEvent): void {
  if (!read.value && event.detail > 0 && performance.now() - shifted < SETTLING_MS) event.stopPropagation();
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
    :class="['bg-foreground text-background absolute z-10 flex flex-wrap items-center gap-2 rounded-md px-3 py-1.5 text-sm shadow-md [&_button]:focus-visible:outline-background!', pinned ? 'inset-x-2 bottom-2 justify-center' : 'left-4']"
    :style="pinned ? undefined : { top: `${read!.top}px` }"
    @mousedown.prevent
    @click.capture="onClick"
    @keydown="onKeydown"
  >
    <template v-if="!read">
      <slot />
      <span v-if="rewrites && !alone" aria-hidden="true" class="bg-background/40 h-5 w-px" />
    </template>
    <template v-if="!alone">
      <span data-selection-count>{{ label }}</span>
      <Button size="sm" variant="secondary" data-carry-copy :disabled="blocked !== null" :title="blocked ?? undefined" :aria-describedby="blocked ? 'carry-unavailable' : undefined" @click="carry(false)">Copy to…</Button>
      <Button size="sm" variant="secondary" data-carry-move :disabled="(blocked ?? moveBlocked) !== null" :title="(blocked ?? moveBlocked) ?? undefined" :aria-describedby="(blocked ?? moveBlocked) ? 'carry-unavailable' : undefined" @click="carry(true)">Move to…</Button>
      <span v-if="blocked ?? moveBlocked" id="carry-unavailable" class="text-xs opacity-80">{{ blocked ?? `Move: ${moveBlocked}` }}</span>
    </template>
  </div>
</template>
