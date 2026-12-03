<script setup lang="ts">
import { ref, watch } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { genreLabel } from "@/landing/genres";
import { step } from "@/lib/roving";

import { STAGE_MARKS, TASK_MARKS } from "./marks";

const props = defineProps<{ entry: StepsEntry; selected: string }>();
const emit = defineEmits<{ select: [stage: string] }>();
const expanded = ref(new Set([props.selected]));
const list = ref<HTMLOListElement | null>(null);

watch(
  () => props.selected,
  (stage) => (expanded.value = new Set([...expanded.value, stage])),
);

function toggle(stage: string): void {
  const next = new Set(expanded.value);
  if (next.has(stage) && stage === props.selected) next.delete(stage);
  else next.add(stage);
  expanded.value = next;
  emit("select", stage);
}

function move(event: KeyboardEvent): void {
  const buttons = [...list.value!.querySelectorAll<HTMLButtonElement>("[data-stage]")];
  const next = step(event.key, buttons.indexOf(event.target as HTMLButtonElement), buttons.length);
  if (next === null) return;
  event.preventDefault();
  buttons[next]!.focus();
}
</script>

<template>
  <nav aria-label="Draft steps" class="flex flex-col gap-2 text-sm">
    <h3 class="font-semibold">{{ genreLabel(entry.genre) }} · steps</h3>
    <p v-if="!entry.known">{{ entry.reason }}</p>
    <ol ref="list" class="flex flex-col gap-1" @keydown="move">
      <li v-for="(stage, index) in entry.stages" :key="stage.id" :data-stage-state="stage.state">
        <button
          type="button"
          data-stage
          :aria-expanded="expanded.has(stage.id)"
          :aria-current="stage.id === entry.current ? 'step' : undefined"
          class="hover:bg-accent flex min-h-11 w-full items-center gap-2 rounded-md px-2 text-left data-[selected]:bg-accent"
          :data-selected="stage.id === selected || undefined"
          @click="toggle(stage.id)"
        >
          <span aria-hidden="true" class="w-4 text-center">{{ STAGE_MARKS[stage.state].icon }}</span>
          <span>{{ index + 1 }}. {{ stage.label }}<span class="sr-only">, </span></span>
          <span class="ms-auto text-xs">{{ STAGE_MARKS[stage.state].words }}</span>
        </button>
        <template v-if="expanded.has(stage.id)">
          <ul class="ms-6 flex flex-col gap-1 py-1">
            <li v-for="task in stage.tasks" :key="task.id" class="flex items-start gap-2">
              <span aria-hidden="true" class="w-4 text-center">{{ TASK_MARKS[task.state].icon }}</span>
              <span>{{ task.label }} <span class="text-muted-foreground text-xs">({{ TASK_MARKS[task.state].words }})</span></span>
            </li>
          </ul>
          <p v-if="stage.commands.length" class="text-muted-foreground ms-6 text-xs">Runs: {{ stage.commands.join(" · ") }}</p>
        </template>
      </li>
    </ol>
  </nav>
</template>
