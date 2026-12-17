<script setup lang="ts">
import { ref } from "vue";
import { RouterLink, useRoute } from "vue-router";

import type { SpecPipelinePayload } from "@/api/generated/draft/spec/status";
import { step } from "@/lib/roving";

import { CHAPTER_MARKS, STOP_MARKS } from "./marks";
import { currentStage, stageRows } from "./stages";

defineProps<{ pipeline: SpecPipelinePayload; stop: string; unit: string | null }>();
const route = useRoute();
const list = ref<HTMLOListElement | null>(null);

function to(stop: string, unit?: string) {
  return { path: route.path, query: { ...route.query, stop, unit } };
}

function move(event: KeyboardEvent): void {
  const links = [...list.value!.querySelectorAll<HTMLAnchorElement>("a")];
  const next = step(event.key, links.indexOf(event.target as HTMLAnchorElement), links.length);
  if (next === null) return;
  event.preventDefault();
  links[next]!.focus();
}
</script>

<!-- The lines between stops are borders on the list items, never an SVG: the list keeps its own keyboard model. -->
<template>
  <nav aria-label="Book pipeline" class="text-sm">
    <ol ref="list" class="flex flex-col" @keydown="move">
      <li v-for="found in stageRows(pipeline)" :key="found.id" class="border-s-2 ps-3" :data-stop="found.id">
        <RouterLink
          :to="to(found.id)"
          replace
          :aria-current="found.id === currentStage(pipeline) ? 'step' : undefined"
          :data-selected="(found.id === stop && !unit) || undefined"
          class="hover:bg-accent data-[selected]:bg-accent flex min-h-11 items-center gap-2 rounded-md px-2"
        >
          <span aria-hidden="true" class="w-4 text-center">{{ STOP_MARKS[found.state].icon }}</span>
          <span>{{ found.label }}<span class="sr-only">, </span></span>
          <span class="ms-auto text-xs">{{ STOP_MARKS[found.state].words }}</span>
        </RouterLink>
        <ol v-if="found.id === 'chapters' && pipeline.units" class="ms-4 flex flex-col">
          <li v-for="(chapter, index) in pipeline.units.chapters" :key="chapter.id" class="border-s ps-3">
            <RouterLink
              :to="to('chapters', chapter.id)"
              replace
              :data-selected="chapter.id === unit || undefined"
              class="hover:bg-accent data-[selected]:bg-accent flex min-h-11 items-center gap-2 rounded-md px-2"
            >
              <span aria-hidden="true" class="w-4 text-center">{{ CHAPTER_MARKS[chapter.state].icon }}</span>
              <span>Chapter {{ index + 1 }}, {{ chapter.title }}<span class="sr-only">, </span></span>
              <span class="ms-auto text-xs">{{ CHAPTER_MARKS[chapter.state].words }}</span>
            </RouterLink>
          </li>
        </ol>
      </li>
    </ol>
  </nav>
</template>
