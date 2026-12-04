<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { ResizablePanel, ResizablePanelGroup } from "@/components/ui/resizable";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { useFarRestore } from "./farRestore";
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
const inner = ref<InstanceType<typeof SidePanel> | null>(null);
const agent = ref<InstanceType<typeof SidePanel> | null>(null);
const flex = ref<{ resize(percent: number): void } | null>(null);
const threePanes = computed(() => layout.tier === "wide" && spec.value.side !== null);
// The Agent is last, and a move resizes the panel left of an edge, so it is never the Agent.
const far = useFarRestore(
  () => spec.value.flex,
  (id, px, group) => {
    if (id === spec.value.flex) flex.value!.resize((px / group) * 100);
    else (id === layout.inner ? inner : side).value!.resize(px);
  },
);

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
  <ResizablePanelGroup v-if="layout.tier !== 'narrow'" :key="`${layout.tier}-${layout.yielded}-${layout.inner}`" direction="horizontal" :keyboard-resize-by="2" @layout="far.layout">
    <template v-if="threePanes && before">
      <SidePanel ref="side" :pane="spec.side!" :order="1" :yielded="layout.yielded">
        <slot name="side" />
        <template v-if="$slots.strip" #strip><slot name="strip" /></template>
      </SidePanel>
      <PaneHandle :pane="spec.side!" @reset="side!.reset()" @drag="far.drag" />
      <template v-if="layout.inner">
        <SidePanel ref="inner" :pane="layout.inner" :order="2"><slot name="inner" /></SidePanel>
        <PaneHandle :pane="layout.inner" @reset="inner!.reset()" @drag="far.drag" />
      </template>
    </template>
    <ResizablePanel :id="spec.flex" ref="flex" :order="3" :min-size="layout.flexMin(spec.flex)">
      <div v-if="layout.tier === 'medium' && $slots.strip" class="flex h-full">
        <div class="w-14 shrink-0 border-e"><slot name="strip" /></div>
        <div class="min-w-0 flex-1"><slot name="flex" /></div>
      </div>
      <slot v-else name="flex" />
    </ResizablePanel>
    <template v-if="threePanes && !before">
      <PaneHandle :pane="spec.side!" @reset="side!.reset()" @drag="far.drag" />
      <SidePanel ref="side" :pane="spec.side!" :order="4"><slot name="side" /></SidePanel>
    </template>
    <PaneHandle pane="agent" @reset="agent!.reset()" @drag="far.drag" />
    <SidePanel ref="agent" pane="agent" :host="hostId(screen, layout.tier, 'agent')" :order="5" />
  </ResizablePanelGroup>
  <NarrowTabs v-else :screen="screen">
    <slot name="narrow"><slot name="flex" /></slot>
  </NarrowTabs>
  <Sheet v-if="(layout.tier === 'medium' || layout.yielded) && spec.side" v-model:open="shell.corpusDrawerOpen">
    <SheetContent :side="before ? 'left' : 'right'" class="gap-0 p-0" @close-auto-focus="restore">
      <SheetTitle class="sr-only">{{ sideTitle }}</SheetTitle>
      <SheetDescription class="sr-only">{{ sideTitle }}, in a drawer.</SheetDescription>
      <slot name="side" />
    </SheetContent>
  </Sheet>
</template>
