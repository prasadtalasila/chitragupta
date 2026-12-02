<script setup lang="ts">
import { ResizableHandle } from "@/components/ui/resizable";
import type { SidePane } from "@/layout/sizes";
import { useLayoutStore } from "@/stores/layout";

const props = defineProps<{ pane: SidePane }>();
const emit = defineEmits<{ reset: [] }>();
const layout = useLayoutStore();

const NAMES: Readonly<Record<SidePane, string>> = {
  corpus: "Resize Corpus pane",
  agent: "Resize Agent pane",
};

// Reka's own Enter collapses the panel before the handle, which for the Agent's handle is the
// Paper. This listener runs first and stops Reka's, so Enter toggles the side pane on both.
function onKeydown(event: KeyboardEvent): void {
  if (event.key !== "Enter") return;
  event.preventDefault();
  layout.setCollapsed(props.pane, !layout.collapsed[props.pane]);
}
</script>

<template>
  <ResizableHandle
    with-handle
    :aria-label="NAMES[pane]"
    @keydown="onKeydown"
    @dblclick="emit('reset')"
  />
</template>
