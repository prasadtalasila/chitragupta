<script setup lang="ts">
import { computed } from "vue";

import { marksLine } from "@/search/words";
import { useMarksStore } from "@/stores/marks";

// `lead`: the screen's own heading, which takes focus after a route change.
const props = defineProps<{ pane: string; title: string; lead?: boolean }>();
const marks = useMarksStore();
const count = computed(() => (props.pane === "paper" ? marks.count : null));
</script>

<template>
  <section
    :id="`${pane}-pane`"
    :data-pane="pane"
    :aria-labelledby="`${pane}-pane-title`"
    tabindex="-1"
    class="@container flex h-full min-h-0 flex-col"
  >
    <div class="flex shrink-0 items-center gap-2 border-b px-3 py-2">
      <slot name="start" />
      <h2
        :id="`${pane}-pane-title`"
        class="text-sm font-semibold"
        v-bind="lead ? { tabindex: -1, 'data-screen-heading': '' } : {}"
      >{{ title }}</h2>
      <p v-if="count !== null" data-match-count class="text-muted-foreground text-xs">{{ marksLine(count) }}</p>
      <slot name="end" />
    </div>
    <slot name="below" />
    <div data-pane-body class="min-h-0 flex-1 overflow-y-auto p-3 text-sm">
      <slot />
    </div>
    <slot name="footer" />
  </section>
</template>
