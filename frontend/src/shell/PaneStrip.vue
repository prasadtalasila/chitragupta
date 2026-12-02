<script setup lang="ts">
import { PanelLeftOpen, PanelRightOpen } from "lucide-vue-next";

import type { SidePane } from "@/layout/sizes";
import { useLayoutStore } from "@/stores/layout";

import IconButton from "./IconButton.vue";
import { TITLES } from "./panes";

defineProps<{ pane: SidePane }>();
const layout = useLayoutStore();
</script>

<template>
  <div class="flex h-full flex-col items-center py-2">
    <IconButton :label="`Show the ${TITLES[pane]} pane`" @click="layout.setCollapsed(pane, false)">
      <PanelLeftOpen v-if="pane === 'corpus'" aria-hidden="true" />
      <PanelRightOpen v-else aria-hidden="true" />
    </IconButton>
  </div>
</template>
