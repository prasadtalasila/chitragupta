<script setup lang="ts">
import { computed } from "vue";

import { marksLine } from "@/search/words";
import SearchBox from "@/shell/SearchBox.vue";
import { useLayoutStore } from "@/stores/layout";
import { useMarksStore } from "@/stores/marks";
import { useShellStore } from "@/stores/shell";

// `lead`: the screen's own heading, which takes focus after a route change. `quiet`: hidden from view, for a pane that
// shows its title in its own content; its row goes too, unless it holds anything else. Below 900px the `lead` pane also
// draws the search bar, outside its scrolling body, which would cut the suggestions off.
const props = defineProps<{ pane: string; title: string; lead?: boolean; quiet?: boolean }>();
const layout = useLayoutStore();
const shell = useShellStore();
const marks = useMarksStore();
const count = computed(() => (props.pane === "paper" ? marks.count : null));
</script>

<template>
  <section
    :id="`${pane}-pane`"
    :data-pane="pane"
    :aria-labelledby="`${pane}-pane-title`"
    tabindex="-1"
    class="@container relative flex h-full min-h-0 flex-col"
  >
    <div class="flex shrink-0 items-center gap-2 border-b px-3 py-2" :class="quiet && 'not-has-[>:not([data-screen-heading])]:sr-only'">
      <slot name="start" />
      <component
        :is="lead ? 'h1' : 'h2'"
        :id="`${pane}-pane-title`"
        :class="['font-semibold', lead ? 'text-lg leading-snug' : 'text-sm', quiet && 'sr-only']"
        v-bind="lead ? { tabindex: -1, 'data-screen-heading': '' } : {}"
      >{{ title }}</component>
      <p v-if="count !== null" data-match-count class="text-muted-foreground text-xs">{{ marksLine(count) }}</p>
      <slot name="end" />
    </div>
    <SearchBox v-if="lead && layout.tier === 'narrow' && shell.searchOpen" class="shrink-0 border-b px-3 py-2" />
    <slot name="below" />
    <div data-pane-body class="min-h-0 flex-1 overflow-y-auto p-3 text-sm">
      <slot />
    </div>
    <slot name="footer" />
  </section>
</template>
