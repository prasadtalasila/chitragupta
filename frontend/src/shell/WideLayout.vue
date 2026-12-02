<script setup lang="ts">
import { computed, ref } from "vue";

import { ResizablePanel, ResizablePanelGroup } from "@/components/ui/resizable";
import { toPercent } from "@/layout/sizes";
import { PAPER_MIN } from "@/layout/tiers";
import { useLayoutStore } from "@/stores/layout";

import PaneHandle from "./PaneHandle.vue";
import { hostId } from "./panes";
import SidePanel from "./SidePanel.vue";

const layout = useLayoutStore();
const corpus = ref<InstanceType<typeof SidePanel> | null>(null);
const agent = ref<InstanceType<typeof SidePanel> | null>(null);
const paperMin = computed(() => toPercent(PAPER_MIN, layout.width));
</script>

<template>
  <ResizablePanelGroup direction="horizontal" :keyboard-resize-by="2">
    <SidePanel ref="corpus" pane="corpus" tier="wide" :order="1" />
    <PaneHandle pane="corpus" @reset="corpus!.reset()" />
    <ResizablePanel id="paper" :order="2" :min-size="paperMin">
      <div :id="hostId('wide', 'paper')" class="h-full" />
    </ResizablePanel>
    <PaneHandle pane="agent" @reset="agent!.reset()" />
    <SidePanel ref="agent" pane="agent" tier="wide" :order="3" />
  </ResizablePanelGroup>
</template>
