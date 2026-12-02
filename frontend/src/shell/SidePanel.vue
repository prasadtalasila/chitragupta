<script setup lang="ts">
import { ref, watch } from "vue";

import { ResizablePanel } from "@/components/ui/resizable";
import { DEFAULTS, MINIMUMS, type SidePane, STRIP } from "@/layout/sizes";
import type { Tier } from "@/layout/tiers";
import { useLayoutStore } from "@/stores/layout";

import PaneStrip from "./PaneStrip.vue";
import { hostId } from "./panes";

interface PanelApi {
  collapse(): void;
  resize(size: number): void;
}

const props = defineProps<{ pane: SidePane; tier: Tier; order: number }>();
const layout = useLayoutStore();
const panel = ref<PanelApi | null>(null);

// The store is the truth: Reka's resize events write it, and this applies a change made anywhere
// else (a handle's Enter, the strip's button, a pane shortcut). Restoring goes to the saved width.
watch(
  () => layout.collapsed[props.pane],
  (collapsed) =>
    collapsed ? panel.value!.collapse() : panel.value!.resize(layout.widths[props.pane]),
);

defineExpose({ reset: () => panel.value!.resize(DEFAULTS[props.pane]) });
</script>

<template>
  <ResizablePanel
    :id="pane"
    ref="panel"
    :order="order"
    size-unit="px"
    :default-size="layout.collapsed[pane] ? STRIP : layout.widths[pane]"
    :min-size="MINIMUMS[pane]"
    collapsible
    :collapsed-size="STRIP"
    @resize="(px: number) => layout.resize(pane, px)"
  >
    <PaneStrip v-if="layout.collapsed[pane]" :pane="pane" />
    <div :id="hostId(tier, pane)" class="h-full" :hidden="layout.collapsed[pane]" />
  </ResizablePanel>
</template>
