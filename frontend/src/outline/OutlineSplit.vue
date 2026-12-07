<script setup lang="ts">
import { computed, defineAsyncComponent, provide, ref, watch } from "vue";

import { Button } from "@/components/ui/button";

import OutlinePane from "./OutlinePane.vue";
import PaperChooser from "./PaperChooser.vue";
import RetrievalList from "./RetrievalList.vue";
import SplitPane from "./SplitPane.vue";
import { OUTLINE, useOutline } from "./useOutline";

const PaperReader = defineAsyncComponent(() => import("@/paper/PaperReader.vue"));

const props = defineProps<{ draft: string; left: "paper" | "retrieval" }>();
const emit = defineEmits<{ changed: [] }>();
const outline = useOutline(
  computed(() => props.draft),
  () => emit("changed"),
);
const paper = ref<string | null>(null);

provide(OUTLINE, outline);
watch(() => props.draft, () => (paper.value = null));
</script>

<template>
  <SplitPane :labels="[left === 'paper' ? 'Paper' : 'Passages', 'Outline']">
    <template #first>
      <RetrievalList v-if="left === 'retrieval'" :outline="outline" />
      <PaperReader v-else-if="paper" :citekey="paper">
        <template #end>
          <Button variant="outline" size="sm" data-change-paper @click="paper = null">Change paper</Button>
        </template>
      </PaperReader>
      <PaperChooser v-else @choose="paper = $event" />
    </template>
    <template #second="{ half }">
      <OutlinePane :outline="outline" :half="half" />
    </template>
  </SplitPane>
</template>
