<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { ResizablePanel, ResizablePanelGroup } from "@/components/ui/resizable";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import ConsolePane from "@/console/ConsolePane.vue";
import { PAPER_MIN } from "@/layout/tiers";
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
// The results list, the rail and the subway sit left of their flexible pane; the details sit right of the table.
const before = computed(() => Boolean(spec.value.before));
const side = ref<InstanceType<typeof SidePanel> | null>(null);
const agent = ref<InstanceType<typeof SidePanel> | null>(null);

// Focus goes back to what opened the drawer, such as the icon strip, which Reka cannot know when it opened by state.
let opener: HTMLElement | null = null;
watch(
  () => shell.corpusDrawerOpen,
  (open) => {
    if (open) opener = document.activeElement as HTMLElement | null;
  },
  { flush: "sync" },
);
function restore(event: Event): void {
  if (!opener?.isConnected) return;
  event.preventDefault();
  opener.focus();
}
</script>

<template>
  <ResizablePanelGroup v-if="layout.tier !== 'narrow'" :key="`${layout.tier}-${layout.yielded}`" direction="horizontal" :keyboard-resize-by="2">
    <ResizablePanel id="work" :order="1" size-unit="px" :min-size="layout.workMin">
      <div data-work-column class="flex h-full flex-col">
        <ResizablePanelGroup direction="horizontal" class="min-h-0 flex-1" :keyboard-resize-by="2">
          <template v-if="layout.sideShown && before">
            <SidePanel ref="side" :pane="spec.side!" :order="1" :yielded="layout.yielded">
              <slot name="side" />
              <template v-if="$slots.strip" #strip><slot name="strip" /></template>
            </SidePanel>
            <PaneHandle :pane="spec.side!" @reset="side!.reset()" />
          </template>
          <ResizablePanel :id="spec.flex" :order="3" size-unit="px" :min-size="PAPER_MIN">
            <div v-if="layout.tier === 'medium' && $slots.strip" class="flex h-full">
              <div class="w-14 shrink-0 border-e"><slot name="strip" /></div>
              <div class="min-w-0 flex-1"><slot name="flex" /></div>
            </div>
            <slot v-else name="flex" />
          </ResizablePanel>
          <template v-if="layout.sideShown && !before">
            <PaneHandle :pane="spec.side!" @reset="side!.reset()" />
            <SidePanel ref="side" :pane="spec.side!" :order="4"><slot name="side" /></SidePanel>
          </template>
        </ResizablePanelGroup>
        <ConsolePane />
      </div>
    </ResizablePanel>
    <PaneHandle pane="agent" @reset="agent!.reset()" />
    <SidePanel ref="agent" pane="agent" :host="hostId(screen, layout.tier, 'agent')" :order="5" />
  </ResizablePanelGroup>
  <NarrowTabs v-else :screen="screen">
    <slot name="narrow"><slot name="flex" /></slot>
    <template v-if="spec.second" #second><slot name="flex" /></template>
  </NarrowTabs>
  <Sheet v-if="(layout.tier === 'medium' || layout.yielded) && spec.side" v-model:open="shell.corpusDrawerOpen">
    <SheetContent :side="before ? 'left' : 'right'" class="gap-0 p-0" @close-auto-focus="restore">
      <SheetTitle class="sr-only">{{ sideTitle }}</SheetTitle>
      <SheetDescription class="sr-only">{{ sideTitle }}, in a drawer.</SheetDescription>
      <slot name="side" />
    </SheetContent>
  </Sheet>
</template>
