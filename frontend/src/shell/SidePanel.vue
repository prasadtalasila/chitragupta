<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { ResizablePanel } from "@/components/ui/resizable";
import { DEFAULTS, foldedWidth, MINIMUMS, type SidePane } from "@/layout/sizes";
import { useLayoutStore } from "@/stores/layout";

import AgentHost from "./AgentHost.vue";
import PaneStrip from "./PaneStrip.vue";

interface PanelApi {
  collapse(): void;
  resize(size: number): void;
}

// `yielded`: drawn in its icon form for this layout only, so it does not resize until the room returns.
const props = defineProps<{ pane: SidePane; order: number; host?: string; yielded?: boolean }>();
const layout = useLayoutStore();
const panel = ref<PanelApi | null>(null);
const folded = computed(() => props.yielded || layout.collapsed[props.pane]);

// The store is the truth: Reka's report of a person's resize writes it, and this applies a change made anywhere
// else (a handle's Enter, the strip's button, a pane shortcut). Restoring goes to the saved width.
watch(
  () => layout.collapsed[props.pane],
  (collapsed) => (collapsed ? panel.value!.collapse() : panel.value!.resize(layout.px[props.pane])),
);

function reset(): void {
  // Drawn at its icons' width only: its saved width may be what leaves it no room.
  if (props.yielded) return layout.resize(props.pane, DEFAULTS[props.pane]);
  layout.handle(props.pane);
  panel.value!.resize(DEFAULTS[props.pane]);
  layout.handle(null);
}

defineExpose({ reset });
</script>

<template>
  <ResizablePanel
    :id="pane"
    ref="panel"
    :order="order"
    size-unit="px"
    :default-size="yielded ? foldedWidth(pane) : layout.px[pane]"
    :min-size="MINIMUMS[pane]"
    :max-size="yielded ? foldedWidth(pane) : undefined"
    collapsible
    :collapsed-size="foldedWidth(pane)"
    @resize="(px: number) => yielded || layout.handling !== pane || layout.resize(pane, px)"
  >
    <template v-if="folded">
      <slot name="strip"><PaneStrip :pane="pane" /></slot>
    </template>
    <AgentHost v-if="host" :id="host" :hidden="folded" />
    <div v-else class="h-full" :hidden="folded"><slot /></div>
  </ResizablePanel>
</template>
