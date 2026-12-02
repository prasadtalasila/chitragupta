<script setup lang="ts">
import { computed, ref } from "vue";

import { ResizablePanel, ResizablePanelGroup } from "@/components/ui/resizable";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { toPercent } from "@/layout/sizes";
import { PAPER_MIN } from "@/layout/tiers";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import PaneHandle from "./PaneHandle.vue";
import { focusPane, hostId } from "./panes";
import SidePanel from "./SidePanel.vue";

const layout = useLayoutStore();
const shell = useShellStore();
const agent = ref<InstanceType<typeof SidePanel> | null>(null);
const paperMin = computed(() => toPercent(PAPER_MIN, layout.width));

function focusCorpus(event: Event): void {
  event.preventDefault();
  focusPane("corpus");
}
</script>

<template>
  <ResizablePanelGroup direction="horizontal" :keyboard-resize-by="2">
    <ResizablePanel id="paper" :order="1" :min-size="paperMin">
      <div :id="hostId('medium', 'paper')" class="h-full" />
    </ResizablePanel>
    <PaneHandle pane="agent" @reset="agent!.reset()" />
    <SidePanel ref="agent" pane="agent" tier="medium" :order="2" />
  </ResizablePanelGroup>
  <Sheet v-model:open="shell.corpusDrawerOpen" :unmount-on-hide="false">
    <SheetContent side="left" keep-mounted class="gap-0 p-0" @open-auto-focus="focusCorpus">
      <SheetTitle class="sr-only">Corpus</SheetTitle>
      <SheetDescription class="sr-only">The Corpus pane, in a drawer.</SheetDescription>
      <div :id="hostId('medium', 'corpus')" class="h-full" />
    </SheetContent>
  </Sheet>
</template>
