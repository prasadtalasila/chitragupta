<script setup lang="ts">
import { Library } from "lucide-vue-next";
import { computed } from "vue";
import { RouterLink } from "vue-router";

import { useLayoutStore } from "@/stores/layout";

const props = defineProps<{ query: string; compact: boolean }>();
const layout = useLayoutStore();
const to = computed(() => {
  const q = props.query.trim();
  return q ? { name: "search", query: { q } } : "/corpus/ledger";
});
</script>

<template>
  <RouterLink
    :to="to"
    aria-label="Open the corpus"
    :title="compact ? 'Open the corpus' : undefined"
    :class="layout.tier === 'narrow' ? 'size-11' : 'h-6'"
    class="border-input text-foreground hover:bg-accent focus-visible:ring-ring pointer-events-auto inline-flex shrink-0 justify-center items-center gap-1 rounded-md border px-1.5 text-xs outline-none focus-visible:ring-2"
  >
    <Library aria-hidden="true" class="size-3.5" />
    <span v-if="!compact">Corpus</span>
  </RouterLink>
</template>
