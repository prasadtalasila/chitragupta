<script setup lang="ts">
import type { Pane } from "@/shell/panes";

defineProps<{ pane: Pane; title: string }>();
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
      <h2 :id="`${pane}-pane-title`" class="text-sm font-semibold">{{ title }}</h2>
      <slot name="end" />
    </div>
    <div data-pane-body class="min-h-0 flex-1 overflow-y-auto p-3 text-sm">
      <slot />
    </div>
    <slot name="footer" />
  </section>
</template>
