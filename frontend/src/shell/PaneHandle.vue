<script setup lang="ts">
import { type ComponentPublicInstance, ref } from "vue";
import { useEventListener } from "@vueuse/core";

import { ResizableHandle } from "@/components/ui/resizable";
import { DEFAULTS, type SidePane, STRIP } from "@/layout/sizes";
import { useLayoutStore } from "@/stores/layout";

const props = defineProps<{ pane: SidePane }>();
const emit = defineEmits<{ reset: []; fit: [px: number]; restore: [px: number, percent: number] }>();
const layout = useLayoutStore();
const handle = ref<ComponentPublicInstance | null>(null);

const NAMES: Readonly<Record<SidePane, string>> = {
  corpus: "Resize Corpus pane",
  list: "Resize results list",
  detail: "Resize details",
  agent: "Resize Agent pane",
};

// Keyboard only: Reka 2.12 lays the whole group out afresh on any change of a panel's minimum, which would
// drop a pointer drag in progress, so pointer drags undo any change to a third panel on release instead.
let pointing = false;
let beforeDrag: { panel: HTMLElement; width: number; px: number; percent: number } | null = null;
useEventListener(window, "pointerup", () => (pointing = false));
// Released when focus moves on, not on blur: Firefox blurs on a reload, and the release lays the group out afresh
// as the page unloads, writing over the widths it saved.
useEventListener(document, "focusin", (event) => {
  if (!(event.target as Element).closest("[data-resize-handle]")) layout.unpin();
});

function farPanels(target: HTMLElement): HTMLElement[] {
  const near = [target.previousElementSibling, target.nextElementSibling];
  return [...target.parentElement!.children].filter(
    (panel) => panel.hasAttribute("data-panel") && !near.includes(panel) && panel.getBoundingClientRect().width > STRIP + 1,
  ) as HTMLElement[];
}

// Reka takes width from a third panel once a neighbour reaches its minimum (fact X1), so every panel but the
// handle's two neighbours keeps its current width while the handle has keyboard focus.
function pinFar(event: Event): void {
  if (pointing) return;
  const far = farPanels(event.currentTarget as HTMLElement);
  layout.pin(Object.fromEntries(far.map((panel) => [panel.id, Math.floor(panel.getBoundingClientRect().width) - 1])));
}

// Reka also takes width from a third panel during a pointer drag; undo any change once the pointer releases.
function onDragging(active: boolean): void {
  if (active) {
    const el = handle.value!.$el as HTMLElement;
    const far = farPanels(el)[0];
    if (!far) {
      beforeDrag = null;
      return;
    }
    const width = far.getBoundingClientRect().width;
    const px = far.id in DEFAULTS ? layout.px[far.id as SidePane] : Math.round(width);
    beforeDrag = { panel: far, width, px, percent: (width / el.parentElement!.getBoundingClientRect().width) * 100 };
    return;
  }
  if (!beforeDrag) return;
  const { panel, width, px, percent } = beforeDrag;
  beforeDrag = null;
  if (Math.abs(panel.getBoundingClientRect().width - width) < 0.5) return;
  if (panel.id in DEFAULTS && layout.px[props.pane] > layout.room - px) emit("fit", layout.room - px);
  emit("restore", px, percent);
}

// Reka's own Enter collapses the panel before the handle, which for the Agent's handle is the
// flexible pane. This listener runs first and stops Reka's, so Enter toggles the side pane.
function onKeydown(event: KeyboardEvent): void {
  if (event.key !== "Enter") return;
  event.preventDefault();
  layout.setCollapsed(props.pane, !layout.collapsed[props.pane]);
}
</script>

<template>
  <ResizableHandle
    ref="handle"
    with-handle
    :aria-label="NAMES[pane]"
    @keydown="onKeydown"
    @dblclick="emit('reset')"
    @dragging="onDragging"
    @pointerdown="pointing = true"
    @focus="pinFar"
  />
</template>
