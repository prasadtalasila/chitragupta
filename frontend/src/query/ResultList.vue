<script setup lang="ts">
import { computed } from "vue";
import { RouterLink, type RouteLocationRaw } from "vue-router";

import PassageRow from "./PassageRow.vue";
import type { QueryMode } from "./url";
import { type Paper, unpickable } from "./words";

const props = defineProps<{ papers: readonly Paper[]; query: string; mode: QueryMode; terms: readonly string[]; ticked: ReadonlySet<number> }>();
const emit = defineEmits<{ toggle: [number: number] }>();
const notes = computed(() => unpickable(props.papers));

// A keyword query's words are marked in the paper it opens; a semantic one has none to mark.
function linkTo(citekey: string): RouteLocationRaw {
  return { name: "paper", params: { citekey }, query: props.mode === "keyword" ? { mark: props.query } : {} };
}
</script>

<template>
  <div class="flex flex-col gap-3">
    <p v-for="note in notes" :key="note" data-query-unpickable class="text-muted-foreground text-xs">{{ note }}</p>
    <ul class="flex flex-col">
      <li v-for="paper in papers" :key="paper.citekey" data-query-paper :data-citekey="paper.citekey" class="flex flex-col gap-1 border-b py-3 first:pt-0">
        <h3 class="font-semibold"><RouterLink :to="linkTo(paper.citekey)" class="rounded-sm underline-offset-2 hover:underline">{{ paper.title ?? paper.citekey }}</RouterLink></h3>
        <p data-query-key class="text-muted-foreground text-xs">{{ [paper.citekey, paper.year].filter(Boolean).join(" · ") }}</p>
        <ul class="mt-1 flex flex-col gap-3">
          <PassageRow v-for="passage in paper.passages" :key="passage.number" :passage="passage" :terms="terms" :ticked="ticked.has(passage.number)" @toggle="emit('toggle', passage.number)" />
        </ul>
      </li>
    </ul>
  </div>
</template>
