<script setup lang="ts">
import { ListChecks } from "lucide-vue-next";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import IconButton from "@/shell/IconButton.vue";

import { STAGE_MARKS, stageName } from "./marks";

defineProps<{ entry: StepsEntry | null }>();
const emit = defineEmits<{ open: [stage: string | null] }>();
</script>

<template>
  <nav aria-label="Draft steps, icons" class="flex h-full flex-col items-center gap-1 py-2">
    <IconButton label="Steps" @click="emit('open', null)"><ListChecks aria-hidden="true" /></IconButton>
    <button
      v-for="(stage, index) in entry?.stages ?? []"
      :key="stage.id"
      type="button"
      :aria-label="stageName(stage, index)"
      :aria-current="stage.id === entry!.current ? 'step' : undefined"
      class="hover:bg-accent flex size-11 items-center justify-center rounded-md text-sm"
      @click="emit('open', stage.id)"
    >
      <span aria-hidden="true">{{ index + 1 }}{{ STAGE_MARKS[stage.state].icon }}</span>
    </button>
  </nav>
</template>
