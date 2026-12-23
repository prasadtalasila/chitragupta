<script setup lang="ts">
import { nextTick, ref } from "vue";

import { focusSearchBox } from "@/search/focus";
import { type BoxMode, useQuickStore } from "@/stores/quick";

const MODES: readonly { mode: BoxMode; label: string }[] = [
  { mode: "find", label: "Find" },
  { mode: "query", label: "Query" },
];
const ARROWS = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"];

const quick = useQuickStore();
const group = ref<HTMLElement | null>(null);

function choose(mode: BoxMode): void {
  focusSearchBox();
  quick.become(mode);
}

// Two choices, so every arrow goes to the other one, and focus with it.
async function onKey(event: KeyboardEvent): Promise<void> {
  if (!ARROWS.includes(event.key)) return;
  event.preventDefault();
  quick.become(quick.mode === "find" ? "query" : "find");
  await nextTick();
  group.value!.querySelector<HTMLElement>('[aria-checked="true"]')!.focus();
}
</script>

<template>
  <div ref="group" role="radiogroup" aria-label="What the box does" class="pointer-events-auto flex shrink-0 gap-0.5" @keydown="onKey">
    <button
      v-for="found in MODES"
      :key="found.mode"
      type="button"
      role="radio"
      :aria-checked="quick.mode === found.mode"
      :tabindex="quick.mode === found.mode ? 0 : -1"
      class="aria-checked:bg-primary aria-checked:text-primary-foreground not-aria-checked:hover:bg-accent h-6 rounded-md px-2 text-xs font-medium"
      @click="choose(found.mode)"
    >{{ found.label }}</button>
  </div>
</template>
