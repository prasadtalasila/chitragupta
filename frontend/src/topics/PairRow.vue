<script setup lang="ts">
import { X } from "lucide-vue-next";

import { Button } from "@/components/ui/button";
import { useTopicsStore } from "@/stores/topics";

import { type Answer, HOPS, type Hops } from "./query";

const PAIR: readonly { answer: Answer; title: string; family?: "overlap" | "semantic" }[] = [
  { answer: "path-overlap", title: "Path · shares papers", family: "overlap" },
  { answer: "path-semantic", title: "Path · semantic", family: "semantic" },
  { answer: "why", title: "Why no edge?" },
];
const HOP_TITLES: Readonly<Record<Hops, string>> = { "1": "1 hop", "2": "2 hops", all: "everything reachable" };

// `path`: the Path view's row, which asks about the pair; the others show how far to reach from the pins.
defineProps<{ path?: boolean }>();
const topics = useTopicsStore();

function hops(event: Event): void {
  topics.settings.hops = (event.target as HTMLSelectElement).value as Hops;
}
</script>

<template>
  <div v-if="topics.settings.pins.length" data-pair-row class="flex shrink-0 flex-wrap items-center gap-2 border-y py-2 text-xs">
    <span class="text-muted-foreground">{{ topics.settings.pins.length === 2 ? "Two pinned:" : "Pinned:" }}</span>
    <ul aria-label="Pinned topics" class="flex flex-wrap gap-1">
      <li v-for="pin in topics.settings.pins" :key="pin" class="bg-secondary flex items-center gap-1 rounded-full px-2 py-0.5" data-chip>
        {{ pin }}
        <button type="button" :aria-label="`Unpin ${pin}`" class="hover:text-foreground text-muted-foreground" @click="topics.togglePin(pin)"><X class="size-3" aria-hidden="true" /></button>
      </li>
    </ul>
    <template v-if="!path">
      <label for="topic-hops" class="text-muted-foreground ms-2">Show</label>
      <select id="topic-hops" :value="topics.settings.hops" class="border-input bg-background h-7 rounded-md border px-1" @change="hops">
        <option v-for="hop in HOPS" :key="hop" :value="hop">{{ HOP_TITLES[hop] }}</option>
      </select>
    </template>
    <template v-else-if="topics.settings.pins.length === 2">
      <template v-for="action in PAIR" :key="action.answer">
        <Button
          v-if="!action.family || topics.settings.families.includes(action.family)"
          size="sm"
          :variant="topics.settings.answer === action.answer ? 'default' : 'outline'"
          :aria-pressed="topics.settings.answer === action.answer"
          :data-ask="action.answer"
          @click="topics.ask(action.answer)"
        >{{ action.title }}</Button>
      </template>
    </template>
  </div>
</template>
