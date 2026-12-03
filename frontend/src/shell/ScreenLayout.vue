<script setup lang="ts">
import { computed, ref } from "vue";

import { ResizablePanel, ResizablePanelGroup } from "@/components/ui/resizable";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import NarrowTabs from "./NarrowTabs.vue";
import PaneHandle from "./PaneHandle.vue";
import { hostId } from "./panes";
import { type Screen, SCREENS } from "./screens";
import SidePanel from "./SidePanel.vue";

const props = defineProps<{ screen: Screen; sideTitle?: string }>();
const layout = useLayoutStore();
const shell = useShellStore();
const spec = computed(() => SCREENS[props.screen]);
// The results list sits left of the reader; the details sit right of the table.
const before = computed(() => spec.value.side === "list");
const side = ref<InstanceType<typeof SidePanel> | null>(null);
const agent = ref<InstanceType<typeof SidePanel> | null>(null);
const threePanes = computed(() => layout.tier === "wide" && spec.value.side !== null);
</script>

<template>
  <ResizablePanelGroup v-if="layout.tier !== 'narrow'" :key="layout.tier" direction="horizontal" :keyboard-resize-by="2">
    <template v-if="threePanes && before">
      <SidePanel ref="side" :pane="spec.side!" :order="1"><slot name="side" /></SidePanel>
      <PaneHandle :pane="spec.side!" @reset="side!.reset()" />
    </template>
    <ResizablePanel :id="spec.flex" :order="2" :min-size="layout.flexMin(spec.flex)">
      <slot name="flex" />
    </ResizablePanel>
    <template v-if="threePanes && !before">
      <PaneHandle :pane="spec.side!" @reset="side!.reset()" />
      <SidePanel ref="side" :pane="spec.side!" :order="3"><slot name="side" /></SidePanel>
    </template>
    <PaneHandle pane="agent" @reset="agent!.reset()" />
    <SidePanel ref="agent" pane="agent" :host="hostId(screen, layout.tier, 'agent')" :order="4" />
  </ResizablePanelGroup>
  <NarrowTabs v-else :screen="screen">
    <slot name="narrow"><slot name="flex" /></slot>
  </NarrowTabs>
  <Sheet v-if="layout.tier === 'medium' && spec.side" v-model:open="shell.corpusDrawerOpen">
    <SheetContent :side="before ? 'left' : 'right'" class="gap-0 p-0">
      <SheetTitle class="sr-only">{{ sideTitle }}</SheetTitle>
      <SheetDescription class="sr-only">{{ sideTitle }}, in a drawer.</SheetDescription>
      <slot name="side" />
    </SheetContent>
  </Sheet>
</template>
