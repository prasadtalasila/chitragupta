<script setup lang="ts">
import { ref } from "vue";

import { ResizablePanel, ResizablePanelGroup } from "@/components/ui/resizable";
import { useLayoutStore } from "@/stores/layout";

import PaneHandle from "./PaneHandle.vue";
import { hostId } from "./panes";
import SidePanel from "./SidePanel.vue";

const layout = useLayoutStore();
const corpus = ref<InstanceType<typeof SidePanel> | null>(null);
const agent = ref<InstanceType<typeof SidePanel> | null>(null);
</script>

<template>
  <ResizablePanelGroup direction="horizontal" :keyboard-resize-by="2">
    <SidePanel ref="corpus" pane="corpus" :host="hostId('workspace', 'wide', 'corpus')" :order="1" />
    <PaneHandle pane="corpus" @reset="corpus!.reset()" @fit="(px) => corpus!.resize(px)" @restore="(px) => agent!.resize(px)" />
    <ResizablePanel id="paper" :order="2" :min-size="layout.flexMin('paper')">
      <div :id="hostId('workspace', 'wide', 'paper')" class="h-full" />
    </ResizablePanel>
    <PaneHandle pane="agent" @reset="agent!.reset()" @fit="(px) => agent!.resize(px)" @restore="(px) => corpus!.resize(px)" />
    <SidePanel ref="agent" pane="agent" :host="hostId('workspace', 'wide', 'agent')" :order="3" />
  </ResizablePanelGroup>
</template>
