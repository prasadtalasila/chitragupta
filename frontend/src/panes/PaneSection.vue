<script setup lang="ts">
import { computed } from "vue";

import { marksLine } from "@/search/words";
import type { Pane } from "@/shell/panes";
import { useSearchStore } from "@/stores/search";

const props = defineProps<{ pane: Pane; title: string }>();
const search = useSearchStore();
// The Corpus pane's header says how many papers match itself, in place of its paper count.
const count = computed(() => (props.pane === "corpus" ? null : search.counts[props.pane]));
</script>

<template>
  <section
    :id="`${pane}-pane`"
    :data-pane="pane"
    :aria-labelledby="`${pane}-pane-title`"
    tabindex="-1"
    class="@container flex h-full min-h-0 flex-col"
    @focusin="search.stepPane = pane"
  >
    <div class="flex shrink-0 items-center gap-2 border-b px-3 py-2">
      <slot name="start" />
      <h2 :id="`${pane}-pane-title`" class="text-sm font-semibold">{{ title }}</h2>
      <p v-if="count !== null" data-match-count class="text-muted-foreground text-xs">{{ marksLine(count) }}</p>
      <slot name="end" />
    </div>
    <div data-pane-body class="min-h-0 flex-1 overflow-y-auto p-3 text-sm">
      <slot />
    </div>
    <slot name="footer" />
  </section>
</template>
