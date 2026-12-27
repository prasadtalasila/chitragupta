<script setup lang="ts">
import { defineAsyncComponent } from "vue";
import { type RouteLocationRaw, RouterLink } from "vue-router";

import { Button } from "@/components/ui/button";
import { paperLink } from "@/usage/links";

// The reader's own chunk, loaded with the first paper opened.
const PaperReader = defineAsyncComponent(() => import("@/paper/PaperReader.vue"));

// `details`: whether there are details to go back to. `page`: the full page, where it takes more than the citekey.
defineProps<{ citekey: string; details: boolean; page?: RouteLocationRaw }>();
defineEmits<{ back: [] }>();

const LINE = 40;
const KEYS: Readonly<Record<string, (text: HTMLElement) => number>> = {
  ArrowDown: () => LINE,
  ArrowUp: () => -LINE,
  PageDown: (text) => text.clientHeight - LINE,
  PageUp: (text) => LINE - text.clientHeight,
  " ": (text) => text.clientHeight - LINE,
  Home: (text) => -text.scrollHeight,
  End: (text) => text.scrollHeight,
};

// The heading has the focus and is outside what scrolls, so the browser's own scrolling keys would do nothing there.
function scroll(event: KeyboardEvent): void {
  const by = KEYS[event.key];
  const text = (event.currentTarget as HTMLElement).querySelector('[role="feed"]')?.parentElement;
  if (!by || !text || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey || !(event.target as Element).matches("[data-reader-heading]")) return;
  event.preventDefault();
  text.scrollBy(0, by(text));
}
</script>

<template>
  <PaperReader :key="citekey" :citekey="citekey" class="min-h-0 flex-1 [&>header]:pe-11" @keydown="scroll">
    <template #start>
      <Button v-if="details" variant="outline" size="sm" @click="$emit('back')">‹ Details</Button>
    </template>
    <template #end>
      <Button as-child variant="outline" size="sm"><RouterLink :to="page ?? paperLink(citekey)">Open full page</RouterLink></Button>
    </template>
  </PaperReader>
</template>
