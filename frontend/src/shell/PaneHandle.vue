<script setup lang="ts">
import { useEventListener } from "@vueuse/core";
import { type ComponentPublicInstance, useTemplateRef } from "vue";

import { ResizableHandle } from "@/components/ui/resizable";
import { type SidePane, STRIP } from "@/layout/sizes";
import { useLayoutStore } from "@/stores/layout";

const props = defineProps<{ pane: SidePane }>();
const emit = defineEmits<{ reset: []; drag: [handle: HTMLElement, dragging: boolean] }>();
const layout = useLayoutStore();
const root = useTemplateRef<ComponentPublicInstance>("root");

const NAMES: Readonly<Record<SidePane, string>> = {
  corpus: "Resize Corpus pane",
  list: "Resize results list",
  detail: "Resize details",
  rail: "Resize draft steps",
  subway: "Resize book pipeline",
  commands: "Resize commands list",
  inspector: "Resize the topic details",
  agent: "Resize Agent pane",
};

// Keyboard only: Reka 2.12 lays the whole group out afresh on any change of a panel's minimum, which would
// drop a pointer drag in progress, so a drag is undone beyond the neighbours when it ends (farRestore.ts).
let pointing = false;
function release(): void {
  pointing = false;
  layout.handle(false);
}
useEventListener(window, ["pointerup", "pointercancel"], release);
// Released when focus moves on, not on blur: Firefox blurs on a reload, and the release lays the group out afresh
// as the page unloads, writing over the widths it saved.
useEventListener(document, "focusin", (event) => {
  if (!(event.target as Element).closest("[data-resize-handle]")) layout.unpin();
});

// Reka takes width from a third panel once a neighbour reaches its minimum (fact X1), so every panel but the
// handle's two neighbours keeps its current width while the handle has keyboard focus.
function pinFar(event: Event): void {
  if (pointing) return;
  const handle = event.currentTarget as HTMLElement;
  const near = [handle.previousElementSibling, handle.nextElementSibling];
  const far = [...handle.parentElement!.children].filter(
    (panel) => panel.hasAttribute("data-panel") && !near.includes(panel) && panel.getBoundingClientRect().width > STRIP + 1,
  );
  layout.pin(Object.fromEntries(far.map((panel) => [panel.id, Math.floor(panel.getBoundingClientRect().width) - 1])));
}

// Reka's own Enter collapses the panel before the handle, which for the Agent's handle is the
// flexible pane. This listener runs first and stops Reka's, so Enter toggles the side pane.
function onKeydown(event: KeyboardEvent): void {
  layout.handle(true);
  if (event.key !== "Enter") return;
  event.preventDefault();
  layout.setCollapsed(props.pane, !layout.collapsed[props.pane]);
}
</script>

<template>
  <ResizableHandle
    ref="root"
    with-handle
    :aria-label="NAMES[pane]"
    @keydown="onKeydown"
    @dblclick="emit('reset')"
    @keyup="layout.handle(false)"
    @blur="layout.handle(false)"
    @pointerdown="
      pointing = true;
      layout.handle(true);
    "
    @focus="pinFar"
    @dragging="(dragging: boolean) => emit('drag', root!.$el, dragging)"
  />
</template>
