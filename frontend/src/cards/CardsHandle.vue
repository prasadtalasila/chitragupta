<script setup lang="ts">
import { GripVertical } from "lucide-vue-next";
import { computed, ref } from "vue";

import HandleMenu from "@/shell/HandleMenu.vue";

import type { View } from "./types";
import { CARDS_MIN, fittedWidth } from "./width";

// Not Reka's splitter, whose look, hit area and keys this repeats: it never sizes a panel added while its view is
// `display: none`, as the cards are, and the way out, a new key on the group, would destroy the editor in the slot.
const props = defineProps<{ view: View; shown: number; total: number }>();
const emit = defineEmits<{ resize: [width: number]; hide: [] }>();
const KEYBOARD_STEP = 0.02;
const largest = computed(() => fittedWidth(Infinity, props.total));
const menu = ref<InstanceType<typeof HandleMenu> | null>(null);
const items = [
  { label: "Make narrow", run: () => emit("resize", CARDS_MIN) },
  { label: "Hide cards", run: () => emit("hide") },
];
let drag: { x: number; width: number } | null = null;

// Pushed against the limit a narrow window sets, the chosen width stays as it was.
function to(width: number): void {
  const next = fittedWidth(Math.round(width), props.total);
  if (next !== props.shown) emit("resize", next);
}

function start(event: PointerEvent): void {
  menu.value!.press(event);
  if (event.button) return;
  (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
  drag = { x: event.clientX, width: props.shown };
}

// The release may never arrive, as when a press opens the context menu.
function move(event: PointerEvent): void {
  if (!(event.buttons & 1)) drag = null;
  if (drag) to(drag.width + drag.x - event.clientX);
}

function onKeydown(event: KeyboardEvent): void {
  const step = event.shiftKey ? props.total : props.total * KEYBOARD_STEP;
  const moves: Record<string, () => void> = {
    ArrowLeft: () => to(props.shown + step),
    ArrowRight: () => to(props.shown - step),
    Home: () => to(props.total),
    End: () => to(CARDS_MIN),
    Enter: () => emit("hide"),
  };
  const act = moves[event.key];
  if (!act) return;
  event.preventDefault();
  act();
}
</script>

<template>
  <!-- By touch the grip reaches 8px over the panel, its padding, so it never covers the header's buttons.
       `mousedown.prevent` leaves focus, and the text's selection, where they were. `min-w-0!`: base.css's 44px targets
       below 900px would take that much from the text. -->
  <div
    data-cards-handle
    role="separator"
    aria-orientation="vertical"
    tabindex="0"
    :aria-label="`Resize the cards panel in ${view === 'edit' ? 'Edit' : 'Read'} view`"
    :aria-valuemin="CARDS_MIN"
    :aria-valuemax="largest"
    :aria-valuenow="shown"
    class="bg-border focus-visible:ring-ring relative z-10 -me-px flex w-px min-w-0! shrink-0 cursor-ew-resize touch-none items-center justify-center select-none after:absolute after:inset-y-0 after:left-1/2 after:w-[11px] after:-translate-x-1/2 focus-visible:ring-1 focus-visible:ring-offset-1 focus-visible:outline-hidden pointer-coarse:after:-right-2 pointer-coarse:after:left-auto pointer-coarse:after:w-6 pointer-coarse:after:translate-x-0"
    @mousedown.prevent
    @pointerdown="start"
    @pointermove="move"
    @pointerup="drag = null"
    @pointercancel="drag = null"
    @lostpointercapture="drag = null"
    @keydown="onKeydown"
  >
    <div class="bg-border z-10 flex h-4 w-3 items-center justify-center rounded-xs border">
      <GripVertical class="size-2.5" />
    </div>
    <HandleMenu ref="menu" :items="items" />
  </div>
</template>
