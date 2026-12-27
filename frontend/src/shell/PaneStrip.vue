<script setup lang="ts">
import { PanelLeftOpen, PanelRightOpen } from "lucide-vue-next";

import { PANE_NAMES, type SidePane, STRIP_NAMES } from "@/layout/sizes";
import { useAgentStore } from "@/stores/agent";
import { useLayoutStore } from "@/stores/layout";

defineProps<{ pane: SidePane }>();
const layout = useLayoutStore();
const agent = useAgentStore();
</script>

<template>
  <button
    type="button"
    :aria-label="`Show the ${PANE_NAMES[pane]}`"
    :title="`Show the ${PANE_NAMES[pane]}`"
    class="group hover:bg-accent focus-visible:ring-ring flex h-full w-full flex-col items-center gap-2 py-2 outline-none focus-visible:ring-2"
    @click="layout.setCollapsed(pane, false)"
  >
    <PanelLeftOpen v-if="pane !== 'agent'" aria-hidden="true" class="size-4" />
    <PanelRightOpen v-else aria-hidden="true" class="size-4" />
    <span data-strip-label class="text-muted-foreground group-hover:text-accent-foreground text-xs font-semibold tracking-wide uppercase [writing-mode:vertical-rl]">{{ STRIP_NAMES[pane] }}</span>
    <span v-if="pane === 'agent' && agent.waiting" class="bg-foreground size-2 rounded-full" data-waiting>
      <span class="sr-only">A card waits for you</span>
    </span>
    <span v-else-if="pane === 'agent' && agent.running" class="size-2 rounded-full bg-emerald-600" data-running>
      <span class="sr-only">The agent is working</span>
    </span>
  </button>
</template>
