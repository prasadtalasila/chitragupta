<script setup lang="ts">
import { ChevronsLeft, ChevronsRight } from "lucide-vue-next";
import { computed } from "vue";

import { paneName, type SidePane } from "@/layout/sizes";
import { useLayoutStore } from "@/stores/layout";

import IconButton from "./IconButton.vue";

const props = defineProps<{ pane: SidePane }>();
const layout = useLayoutStore();
// A left pane hides only where it stands beside the main one; in a drawer or its icon form it already is out of the way.
const shown = computed(() => (props.pane === "agent" ? layout.tier !== "narrow" : layout.sideShown && !layout.yielded));
</script>

<template>
  <IconButton v-if="shown" :label="`Hide the ${paneName(pane, layout.screen)}`" class="size-7" @click="layout.setCollapsed(pane, true)">
    <ChevronsRight v-if="pane === 'agent'" aria-hidden="true" />
    <ChevronsLeft v-else aria-hidden="true" />
  </IconButton>
</template>
