<script setup lang="ts">
import { Archive, ClipboardList, Coins, FolderOpen, ListChecks, PenLine, SearchCheck } from "lucide-vue-next";
import { computed } from "vue";

import IconButton from "@/shell/IconButton.vue";

import { CATALOGUE, type Group, GROUPS } from "./catalogue";

const ICONS = { prepare: ClipboardList, draft: PenLine, review: SearchCheck, cost: Coins, backup: Archive, dossier: FolderOpen } as const;

const props = defineProps<{ ticked: readonly string[]; current: string }>();
const emit = defineEmits<{ open: [group: Group | null] }>();
const currentGroup = computed(() => CATALOGUE.find((found) => found.id === props.current)!.group);
const groups = computed(() => GROUPS.filter((group) => group.id === currentGroup.value || CATALOGUE.some((found) => found.group === group.id && props.ticked.includes(found.id))));
</script>

<template>
  <nav aria-label="Draft steps, icons" class="flex h-full flex-col items-center gap-1 py-2">
    <IconButton label="Steps" @click="emit('open', null)"><ListChecks aria-hidden="true" /></IconButton>
    <IconButton
      v-for="group in groups"
      :key="group.id"
      :label="group.label"
      :data-group-icon="group.id"
      :aria-current="group.id === currentGroup ? 'true' : undefined"
      @click="emit('open', group.id)"
    >
      <component :is="ICONS[group.id]" aria-hidden="true" />
    </IconButton>
  </nav>
</template>
