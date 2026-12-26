<script setup lang="ts">
import { computed, provide, ref } from "vue";

import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useShellWidth } from "@/composables/useShellWidth";
import { PAPER_MIN } from "@/layout/tiers";
import { useLayoutStore } from "@/stores/layout";

import { type Half, SPLIT } from "./split";

// `closed`: the first half has the whole width; as two tabs, both stay, and `tab` says which shows.
const props = defineProps<{ labels: readonly [string, string]; closed?: boolean }>();
const layout = useLayoutStore();
const root = ref<HTMLElement | null>(null);
const width = ref(Infinity);
const tab = defineModel<Half>("tab", { default: "first" });

// The pane's own width, as DraftDocument measures it: two halves of the pane's minimum each, or tabs.
const measured = computed(() => root.value?.closest<HTMLElement>("[data-pane]") ?? root.value);
useShellWidth(measured, (found) => (width.value = found));
const tabbed = computed(() => width.value < 2 * PAPER_MIN || layout.tier !== "wide");
const label = computed(() => props.labels.join(" | "));

function show(half: Half): void {
  tab.value = half;
}

provide(SPLIT, { tabbed, show });
defineExpose({ tabbed, show });
</script>

<template>
  <div ref="root" class="flex h-full min-h-0 flex-col gap-2" data-split :data-tabbed="tabbed || undefined">
    <Tabs v-if="tabbed" v-model="tab" class="shrink-0">
      <TabsList :aria-label="label">
        <TabsTrigger value="first">{{ labels[0] }}</TabsTrigger>
        <TabsTrigger value="second">{{ labels[1] }}</TabsTrigger>
      </TabsList>
    </Tabs>
    <div :class="['grid min-h-0 flex-1 gap-3', tabbed || closed ? 'grid-cols-1' : 'grid-cols-2']">
      <div v-show="!tabbed || tab === 'first'" data-split-first class="flex min-h-0 min-w-0 flex-col">
        <slot name="first" />
      </div>
      <div v-show="tabbed ? tab === 'second' : !closed" data-split-second class="flex min-h-0 min-w-0 flex-col">
        <slot name="second" :half="!tabbed" />
      </div>
    </div>
  </div>
</template>
