<script setup lang="ts">
import { PanelLeftOpen } from "lucide-vue-next";

import { PANE_NAMES, type SidePane } from "@/layout/sizes";

import IconButton from "./IconButton.vue";
import { useSidePane } from "./useSidePane";

defineProps<{ pane: SidePane }>();
const side = useSidePane();
</script>

<template>
  <IconButton :label="`Show the ${PANE_NAMES[pane]}`" data-open-pane @click="side.open()"><PanelLeftOpen aria-hidden="true" /></IconButton>
</template>
