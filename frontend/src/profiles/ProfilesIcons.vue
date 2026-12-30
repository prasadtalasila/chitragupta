<script setup lang="ts">
import { Users } from "lucide-vue-next";

import IconButton from "@/shell/IconButton.vue";
import OpenPane from "@/shell/OpenPane.vue";

import { PROFILE_GROUPS, type ProfileGroup } from "./views";

const ICONS = { readers: Users } as const;

const emit = defineEmits<{ open: [group: ProfileGroup] }>();
</script>

<template>
  <nav aria-label="Profiles, icons" class="flex h-full flex-col items-center gap-1 py-2">
    <OpenPane pane="profiles" />
    <IconButton v-for="group in PROFILE_GROUPS" :key="group.id" :label="group.label" :data-group-icon="group.id" aria-current="true" @click="emit('open', group.id)">
      <component :is="ICONS[group.id]" aria-hidden="true" />
    </IconButton>
  </nav>
</template>
