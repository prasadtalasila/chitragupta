<script setup lang="ts">
import { computed, defineAsyncComponent, ref } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";

import PaperChooser from "./PaperChooser.vue";
import RetrievalList from "./RetrievalList.vue";
import type { Outline } from "./useOutline";

const PaperReader = defineAsyncComponent(() => import("@/paper/PaperReader.vue"));

const props = defineProps<{ outline: Outline; entry: StepsEntry | null; shown: boolean }>();
const emit = defineEmits<{ logged: [] }>();
const root = ref<HTMLElement | null>(null);
const tab = ref<"search" | "paper">("search");
const paper = ref<string | null>(null);

// What the dossier holds of this draft's retrieval and evidence, as the steps report it.
const told = computed(() => {
  const tasks = props.entry?.stages.find((stage) => stage.id === "evidence")?.tasks ?? [];
  return tasks.filter(({ state }) => state === "done" || state === "pending").map(({ evidence }) => evidence).join(" ");
});

defineExpose({ focus: () => root.value!.querySelector<HTMLElement>('[role="tab"][aria-selected="true"]')!.focus() });
</script>

<!-- One reader at a time: after a sync only the paper on show is read again, and the paper store keeps the place. -->
<template>
  <section ref="root" data-retrieval-pane aria-label="Retrieval" class="flex h-full min-h-0 flex-col gap-2">
    <Tabs v-model="tab" class="shrink-0">
      <TabsList aria-label="Retrieval">
        <TabsTrigger value="search" class="flex-none" data-retrieval-tab="search">Search all papers</TabsTrigger>
        <TabsTrigger value="paper" class="flex-none" data-retrieval-tab="paper">One paper</TabsTrigger>
      </TabsList>
    </Tabs>
    <div v-show="tab === 'search'" class="flex min-h-0 flex-1 flex-col">
      <RetrievalList :outline="outline" :told="told" :shown="shown && tab === 'search'" @logged="emit('logged')" />
    </div>
    <div v-show="tab === 'paper'" class="flex min-h-0 flex-1 flex-col">
      <PaperReader v-if="paper && shown && tab === 'paper'" :citekey="paper">
        <template #end>
          <Button variant="outline" size="sm" data-change-paper @click="paper = null">Change paper</Button>
        </template>
      </PaperReader>
      <PaperChooser v-else-if="!paper" @choose="paper = $event" />
    </div>
  </section>
</template>
