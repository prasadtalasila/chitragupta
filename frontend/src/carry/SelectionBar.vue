<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import { Button } from "@/components/ui/button";

import { blocksOf, type Lines, type Picked, readLines, splitLines, touched } from "./where";

// Shown for a non-empty selection in the draft panel, and never changes it: the blocks it touches are worked out
// again when a button is clicked, and pressing one keeps the selection and the focus where they were. The slot stands
// first for a selection in the editor. `alone`: nothing else is offered, as for a LaTeX draft.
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
    data-selection-bar
    role="toolbar"
    aria-label="Selection"
    :class="['bg-foreground text-background absolute z-10 flex flex-wrap items-center gap-2 rounded-md px-3 py-1.5 text-sm shadow-md [&_button]:focus-visible:outline-background!', pinned ? 'inset-x-2 bottom-2 justify-center' : 'left-4']"
    :style="pinned ? undefined : { top: `${read!.top}px` }"
    @mousedown.prevent
    @keydown="onKeydown"
  >
    <template v-if="!read">
      <slot />
      <span v-if="$slots.default && !alone" aria-hidden="true" class="bg-background/40 h-5 w-px" />
    </template>
    <template v-if="!alone">
      <span data-selection-count>{{ label }}</span>
      <Button size="sm" variant="secondary" data-carry-copy :disabled="blocked !== null" :title="blocked ?? undefined" @click="carry(false)">Copy to…</Button>
      <Button size="sm" variant="secondary" data-carry-move :disabled="(blocked ?? moveBlocked) !== null" :title="(blocked ?? moveBlocked) ?? undefined" @click="carry(true)">Move to…</Button>
      <span v-if="blocked ?? moveBlocked" class="text-xs opacity-80">{{ blocked ?? `Move: ${moveBlocked}` }}</span>
    </template>
  </div>
</template>
