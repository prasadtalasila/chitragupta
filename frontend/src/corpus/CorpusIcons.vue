<script setup lang="ts">
import { Library, Network, Quote, RefreshCw, Wrench } from "lucide-vue-next";

import IconButton from "@/shell/IconButton.vue";
import OpenPane from "@/shell/OpenPane.vue";

import { CORPUS_GROUPS, type CorpusGroup } from "./views";

const ICONS = { papers: Library, topics: Network, citations: Quote, maintain: RefreshCw, project: Wrench } as const;

defineProps<{ current: CorpusGroup }>();
const emit = defineEmits<{ open: [group: CorpusGroup] }>();
</script>

<template>
  <nav aria-label="Corpus, icons" class="flex h-full flex-col items-center gap-1 py-2">
    <OpenPane pane="menu" />
    <IconButton
      v-for="group in CORPUS_GROUPS"
      :key="group.id"
      :label="group.label"
      :data-group-icon="group.id"
      :aria-current="group.id === current ? 'true' : undefined"
      @click="emit('open', group.id)"
    >
      <component :is="ICONS[group.id]" aria-hidden="true" />
    </IconButton>
  </nav>
</template>
