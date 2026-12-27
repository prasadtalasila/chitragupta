<script setup lang="ts">
import { useEventListener } from "@vueuse/core";
import { computed, ref } from "vue";

import { ResizableHandle } from "@/components/ui/resizable";
import type { SidePane } from "@/layout/sizes";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { inDrawer } from "./collapse";
import HandleMenu from "./HandleMenu.vue";

const props = defineProps<{ pane: SidePane }>();
const emit = defineEmits<{ reset: [] }>();
const layout = useLayoutStore();
const shell = useShellStore();
const menu = ref<InstanceType<typeof HandleMenu> | null>(null);
// In its icon form for want of room, whatever the person chose.
const yielded = computed(() => props.pane !== "agent" && inDrawer(layout));
const items = computed(() => [
  { label: "Reset width", run: () => emit("reset") },
  yielded.value || layout.collapsed[props.pane] ? { label: "Show pane", run: show } : { label: "Hide pane", run: () => layout.setCollapsed(props.pane, true) },
]);

function show(): void {
  if (yielded.value) shell.corpusDrawerOpen = true;
  else layout.setCollapsed(props.pane, false);
}

function onPointerdown(event: PointerEvent): void {
  layout.handle(props.pane);
  menu.value!.press(event);
}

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
  <!-- Over both panes, as wide to press as Reka's own reach for the mouse, and as the cards' handle by touch.
       `mousedown.prevent`: the focus a touch's late mousedown moves here would close the menu it has opened. -->
  <ResizableHandle
    with-handle
    class="z-10 after:w-[11px] pointer-coarse:after:w-6"
    :aria-label="pane === 'files' && layout.screen === 'review' ? 'Resize the review list' : NAMES[pane]"
    @keydown="onKeydown"
    @keyup="layout.handle(null)"
    @blur="layout.handle(null)"
    @mousedown.prevent
    @pointerdown="onPointerdown"
    @dragging="(dragging: boolean) => layout.holdYield(dragging)"
  />
  <HandleMenu ref="menu" :items="items" />
</template>
