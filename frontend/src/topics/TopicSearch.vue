<script setup lang="ts">
import { computed, ref } from "vue";

import { useTopicsStore } from "@/stores/topics";

import { matches } from "./rows";

const SHOWN = 8;

const props = defineProps<{ suggest: boolean }>();
const topics = useTopicsStore();
const active = ref(0);
const open = ref(false);
// What the type-ahead offers: drawn topics whose label or terms match, not yet pinned.
const offered = computed(() => {
  const text = topics.settings.q.trim();
  if (!text) return [];
  return topics.graph.value!.topics.filter((topic) => !topics.settings.pins.includes(topic.label) && matches(topic, text)).slice(0, SHOWN);
});
const listed = computed(() => props.suggest && open.value && offered.value.length > 0);

function typed(event: Event): void {
  topics.settings.q = (event.target as HTMLInputElement).value;
  active.value = 0;
  open.value = true;
}

function pin(label: string): void {
  topics.togglePin(label);
  topics.settings.q = "";
  open.value = false;
}

function step(by: number): void {
  if (!offered.value.length) return;
  active.value = (active.value + by + offered.value.length) % offered.value.length;
  open.value = true;
}

// Esc closes an open type-ahead first and clears the box after; it never touches a pinned chip.
function escape(event: KeyboardEvent): void {
  if (listed.value) open.value = false;
  else if (topics.settings.q) topics.settings.q = "";
  else return;
  event.stopPropagation();
}

function enter(): void {
  const chosen = offered.value[active.value];
  if (chosen) pin(chosen.label);
}
</script>

<template>
  <div class="relative" data-topic-search>
    <input
      type="search"
      role="combobox"
      :aria-expanded="listed"
      aria-controls="topic-suggestions"
      aria-autocomplete="list"
      :aria-activedescendant="listed ? `topic-suggestion-${active}` : undefined"
      :aria-label="suggest ? 'Find a topic: Enter pins it' : 'Filter topics: Enter pins the first'"
      :placeholder="suggest ? 'Find a topic…' : 'Filter topics…'"
      :value="topics.settings.q"
      class="border-input bg-background h-8 w-48 rounded-md border px-2 text-sm"
      @input="typed"
      @keydown.down.prevent="step(1)"
      @keydown.up.prevent="step(-1)"
      @keydown.enter.prevent="enter"
      @keydown.esc="escape"
      @blur="open = false"
    >
    <ul v-if="listed" id="topic-suggestions" role="listbox" aria-label="Topics" class="absolute z-10 mt-1 w-64 rounded-md border bg-background p-1 shadow">
      <li
        v-for="(topic, index) in offered"
        :id="`topic-suggestion-${index}`"
        :key="topic.label"
        role="option"
        :aria-selected="index === active"
        :class="['cursor-pointer rounded px-2 py-1', index === active ? 'bg-accent' : '']"
        @mousedown.prevent="pin(topic.label)"
      >{{ topic.label }}</li>
    </ul>
  </div>
</template>
