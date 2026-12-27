<script setup lang="ts">
import { useEventListener } from "@vueuse/core";
import { onBeforeUnmount, onUnmounted, ref } from "vue";

import { Popover, PopoverContent } from "@/components/ui/popover";
import { NEAR, usePresses } from "@/panes/presses";

defineProps<{ items: readonly { label: string; run(): void }[] }>();

// How far in pixels a press may slip and still not be a drag.
const SLIP = 3;

const presses = usePresses();
const open = ref(false);
const name = ref("");
let at = { x: 0, y: 0 };
// The one object throughout: Reka passes on no reference that was missing when the popover was made.
const place = { getBoundingClientRect: () => new DOMRect(at.x, at.y, 0, 0) };
let handle: HTMLElement | null = null;
let start: { x: number; y: number; opens: boolean } | null = null;

const slipped = (event: PointerEvent) => Math.hypot(event.clientX - start!.x, event.clientY - start!.y) > SLIP;

function close(): void {
  open.value = false;
  handle!.focus({ preventScroll: true });
}

// The handle's own `pointerdown`. One while the menu is open only closes it, or begins a drag.
function press(event: PointerEvent): void {
  handle = event.currentTarget as HTMLElement;
  presses.starts(event);
  const again = presses.repeated();
  const closes = open.value && !again;
  if (closes) {
    presses.closed();
    close();
  }
  start = event.button ? null : { x: event.clientX, y: event.clientY, opens: !again && !closes };
}

// Ahead of the handle's and Reka's own listeners, so that a click moves no pane. A pointer's move comes before the
// mouse's or the finger's that tells of the same one.
useEventListener(
  window,
  ["pointermove", "mousemove", "touchmove"],
  (event: Event) => {
    if (start === null) return;
    if (event.type === "pointermove" && slipped(event as PointerEvent)) {
      start = null;
      if (open.value) close();
    } else event.stopPropagation();
  },
  { capture: true, passive: true },
);
useEventListener(window, "pointercancel", () => (start = null), { capture: true });
useEventListener(
  window,
  "pointerup",
  (event: PointerEvent) => {
    const opens = start?.opens && !slipped(event);
    start = null;
    if (!opens) return;
    at = { x: event.clientX, y: event.clientY };
    name.value = `${handle!.getAttribute("aria-label")}, actions`;
    presses.opened();
    open.value = true;
  },
  { capture: true },
);
// The handle has moved from under it.
useEventListener(window, "resize", () => open.value && close());

// A second quick press would close what the first one opened.
function kept(event: Event): void {
  if (presses.repeated()) event.preventDefault();
}

function escaped(): void {
  presses.over();
  close();
}

// First, so that an action which moves the focus, or takes the handle away, has the last word.
function pick(item: { run(): void }): void {
  close();
  item.run();
}

let lost = false;
onBeforeUnmount(() => (lost = open.value || (handle !== null && document.activeElement === handle)));
// After the popover has given the focus back, which it does in a task of its own.
onUnmounted(() => {
  if (!lost) return;
  setTimeout(() => {
    if (document.activeElement === document.body) document.querySelector<HTMLElement>("[data-screen-heading]")?.focus({ preventScroll: true });
  });
});

defineExpose({ press });
</script>

<template>
  <Popover v-model:open="open">
    <PopoverContent
      data-handle-menu
      :aria-label="name"
      :reference="place"
      :side-offset="NEAR"
      :collision-padding="8"
      class="w-max p-0"
      @escape-key-down="escaped"
      @pointer-down-outside="kept"
    >
      <div class="flex flex-col p-1" @pointerdown.capture="presses.began" @mousedown.capture="presses.swallow" @touchstart.capture="presses.swallow" @pointerup.capture="presses.swallow" @click.capture="presses.swallow">
        <button v-for="item in items" :key="item.label" type="button" class="hover:bg-accent flex min-h-11 items-center rounded-sm px-3 text-start text-sm" @click="pick(item)">{{ item.label }}</button>
      </div>
    </PopoverContent>
  </Popover>
</template>
