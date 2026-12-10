<script setup lang="ts">
import { useEventListener } from "@vueuse/core";

import { ResizableHandle } from "@/components/ui/resizable";
import type { SidePane } from "@/layout/sizes";
import { useLayoutStore } from "@/stores/layout";

const props = defineProps<{ pane: SidePane }>();
const emit = defineEmits<{ reset: [] }>();
const layout = useLayoutStore();

const NAMES: Readonly<Record<SidePane, string>> = {
  list: "Resize results list",
  rail: "Resize draft steps",
  subway: "Resize book pipeline",
  menu: "Resize the corpus menu",
  files: "Resize the file list",
  agent: "Resize Agent pane",
};

useEventListener(window, ["pointerup", "pointercancel"], () => layout.handle(null));

// Reka's own Enter collapses the panel before the handle, which for the Agent's handle is the
// flexible pane. This listener runs first and stops Reka's, so Enter toggles the side pane.
function onKeydown(event: KeyboardEvent): void {
  layout.handle(props.pane);
  if (event.key !== "Enter") return;
  event.preventDefault();
  layout.setCollapsed(props.pane, !layout.collapsed[props.pane]);
}
</script>

<template>
  <ResizableHandle
    with-handle
    :aria-label="pane === 'files' && layout.screen === 'review' ? 'Resize the review list' : NAMES[pane]"
    @keydown="onKeydown"
    @dblclick="emit('reset')"
    @keyup="layout.handle(null)"
    @blur="layout.handle(null)"
    @pointerdown="layout.handle(pane)"
    @dragging="(dragging: boolean) => layout.holdYield(dragging)"
  />
</template>
