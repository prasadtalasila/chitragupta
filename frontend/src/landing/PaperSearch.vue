<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";

import CorpusButton from "@/search/CorpusButton.vue";
import { useLayoutStore } from "@/stores/layout";

const router = useRouter();
const text = ref("");
const layout = useLayoutStore();

// No suggestions here: the top bar's box has them, and two lists on one screen would compete for the arrow keys.
function find(): void {
  const q = text.value.trim();
  void router.push({ name: "search", query: q ? { q } : {} });
}
</script>

<template>
  <form role="search" aria-label="Find a paper" class="relative flex gap-1" @submit.prevent="find">
    <input
      v-model="text"
      type="search"
      aria-label="Find a paper: citekey, author or title"
      placeholder="Find a paper: citekey, author or title"
      class="border-input bg-background h-9 w-full rounded-md border px-3 text-sm"
      :class="{ 'pe-24': layout.tier === 'wide', 'pe-12': layout.tier === 'medium' }"
    >
    <CorpusButton v-if="layout.tier === 'narrow'" :query="text" compact />
    <div v-else class="pointer-events-none absolute inset-y-0 right-1.5 flex items-center">
      <CorpusButton :query="text" :compact="layout.tier !== 'wide'" />
    </div>
  </form>
</template>
