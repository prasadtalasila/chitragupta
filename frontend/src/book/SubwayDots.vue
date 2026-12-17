<script setup lang="ts">
import type { SpecPipelinePayload } from "@/api/generated/draft/spec/status";

import { chapterName, CHAPTER_MARKS, STOP_MARKS, stopName } from "./marks";
import { currentStage, stageRows } from "./stages";

defineProps<{ pipeline: SpecPipelinePayload | null }>();
const emit = defineEmits<{ select: [stop: string, unit?: string] }>();
</script>

<template>
  <nav aria-label="Book pipeline, dots" class="flex h-full flex-col items-center gap-1 overflow-y-auto py-2">
    <template v-for="found in pipeline ? stageRows(pipeline) : []" :key="found.id">
      <button
        type="button"
        :aria-label="stopName(found)"
        :aria-current="found.id === currentStage(pipeline!) ? 'step' : undefined"
        class="hover:bg-accent flex size-11 shrink-0 items-center justify-center rounded-md"
        @click="emit('select', found.id)"
      >
        <span aria-hidden="true">{{ STOP_MARKS[found.state].icon }}</span>
      </button>
      <template v-if="found.id === 'chapters'">
        <button
          v-for="(chapter, index) in pipeline!.units?.chapters ?? []"
          :key="chapter.id"
          type="button"
          :aria-label="chapterName(chapter, index)"
          class="hover:bg-accent flex size-11 shrink-0 items-center justify-center rounded-md text-xs"
          @click="emit('select', 'chapters', chapter.id)"
        >
          <span aria-hidden="true">{{ CHAPTER_MARKS[chapter.state].icon }}</span>
        </button>
      </template>
    </template>
  </nav>
</template>
