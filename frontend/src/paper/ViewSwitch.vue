<script setup lang="ts">
import { useId } from "vue";

import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";

export type View = "text" | "pdf";

// `why`: why PDF is greyed out, or null; empty while that is being asked.
const props = defineProps<{ why: string | null }>();
const view = defineModel<View>({ required: true });
const says = useId();

function choose(next: string | number): void {
  if (next === "text" || props.why === null) view.value = next as View;
}
</script>

<!-- aria-disabled, not disabled: PDF keeps its focus, and with it its reason. -->
<template>
  <Tabs :model-value="view" activation-mode="manual" data-view-switch class="shrink-0" @update:model-value="choose">
    <TabsList aria-label="Text | PDF" class="h-8">
      <TabsTrigger value="text">Text</TabsTrigger>
      <TabsTrigger value="pdf" :aria-disabled="why !== null || undefined" :aria-describedby="why ? says : undefined" :class="why !== null && 'opacity-50'">PDF</TabsTrigger>
    </TabsList>
    <span v-if="why" :id="says" class="sr-only">{{ why }}</span>
  </Tabs>
</template>
