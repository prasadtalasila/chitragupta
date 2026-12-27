<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

import StyleFindings from "./StyleFindings.vue";
import WriteLike from "./WriteLike.vue";

const PAPERS = "papers";
const TAB = "text-foreground data-[state=active]:border-foreground h-auto flex-none rounded-none border-0 border-b-3 px-1 py-2 text-base font-normal data-[state=active]:bg-transparent data-[state=active]:font-semibold data-[state=active]:shadow-none dark:data-[state=active]:bg-transparent";

// `changed` is a prop, not an emit, here and in both tabs: Vue drops an emit once the person has left the step, and a run
// may end after that.
defineProps<{ draft: string; stage?: StepsEntry["stage"]; onChanged?: () => void }>();
const route = useRoute();
const router = useRouter();
const shown = ref<{ reload(): Promise<void> } | null>(null);
const tab = computed(() => (route.query.tab === PAPERS ? PAPERS : "check"));

function choose(next: string | number): void {
  void router.replace({ query: { ...route.query, tab: next === PAPERS ? PAPERS : undefined } });
}

defineExpose({ reload: () => shown.value?.reload() });
</script>

<template>
  <Tabs data-style-page activation-mode="manual" :model-value="tab" class="gap-4 text-sm" @update:model-value="choose">
    <TabsList aria-label="Style" class="h-auto w-full justify-start gap-5 rounded-none border-b bg-transparent p-0">
      <TabsTrigger value="check" :class="TAB">Check this draft</TabsTrigger>
      <TabsTrigger :value="PAPERS" :class="TAB">Papers to write like</TabsTrigger>
    </TabsList>
    <TabsContent value="check"><StyleFindings ref="shown" :draft="draft" @changed="onChanged?.()" /></TabsContent>
    <TabsContent :value="PAPERS"><WriteLike ref="shown" :draft="draft" :stage="stage" @changed="onChanged?.()" /></TabsContent>
  </Tabs>
</template>
