<script setup lang="ts">
import { PanelLeftOpen } from "lucide-vue-next";

import { paneName, type SidePane } from "@/layout/sizes";
import { useLayoutStore } from "@/stores/layout";

import IconButton from "./IconButton.vue";
import { useSidePane } from "./useSidePane";

defineProps<{ pane: SidePane }>();
const layout = useLayoutStore();
const side = useSidePane();
</script>

<template>
  <IconButton :label="`Show the ${paneName(pane, layout.screen)}`" data-open-pane @click="side.open()"><PanelLeftOpen aria-hidden="true" /></IconButton>
</template>
