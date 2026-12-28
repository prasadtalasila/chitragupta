<script setup lang="ts">
import { computed, ref } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import { step as moved } from "@/lib/roving";

import { CATALOGUE, type Group, GROUPS, markOf, type Step } from "./catalogue";

const advanced = defineModel<boolean>("advanced", { required: true });
// `next`: the step the next line names. `only`: the one group an icon opened, in the medium tier's sheet.
const props = defineProps<{ ticked: readonly string[]; current: string; entry: StepsEntry | null; only?: Group | null; staleRender?: boolean; asides?: Readonly<Record<string, string | undefined>>; next?: string | null }>();
const emit = defineEmits<{ select: [id: string]; tick: [id: string]; palette: [] }>();
const list = ref<HTMLElement | null>(null);

// The ticked steps, and the open one even when it is not ticked.
const groups = computed(() =>
  GROUPS.filter((group) => !props.only || group.id === props.only)
    .map((group) => ({ ...group, steps: CATALOGUE.filter((found) => found.group === group.id && (props.ticked.includes(found.id) || found.id === props.current)) }))
    .filter((group) => group.steps.length),
);

function untickedOpen(found: Step): boolean {
  return found.id === props.current && !props.ticked.includes(found.id);
}

function move(event: KeyboardEvent): void {
  const buttons = [...list.value!.querySelectorAll<HTMLButtonElement>("[data-step-id]")];
  const next = moved(event.key, buttons.indexOf(event.target as HTMLButtonElement), buttons.length);
  if (next === null) return;
  event.preventDefault();
  buttons[next]!.focus();
}
</script>

<template>
  <nav aria-label="Draft steps" class="flex flex-col gap-3 text-sm">
    <div role="group" aria-label="Steps shown" class="flex gap-1">
      <ToggleButton :pressed="!advanced" data-menu-mode="guided" @click="advanced = false">Guided</ToggleButton>
      <ToggleButton :pressed="advanced" data-menu-mode="advanced" @click="advanced = true">Advanced</ToggleButton>
    </div>
    <div ref="list" class="flex flex-col gap-3" @keydown="move">
      <section v-for="group in groups" :key="group.id" :aria-labelledby="`step-group-${group.id}`" :data-group="group.id">
        <h3 :id="`step-group-${group.id}`" class="text-muted-foreground mb-1 text-xs font-semibold uppercase">{{ group.label }}</h3>
        <ul class="flex flex-col gap-0.5">
          <li v-for="found in group.steps" :key="found.id" class="flex flex-col">
            <button
              type="button"
              :data-step-id="found.id"
              :aria-current="found.id === current ? 'page' : undefined"
              class="hover:bg-accent aria-[current=page]:bg-accent group flex min-h-11 w-full items-center gap-2 rounded-md px-2 text-left"
              @click="emit('select', found.id)"
            >
              <span aria-hidden="true" class="w-4 text-center">{{ markOf(found, entry, staleRender)?.icon }}</span>
              <span>{{ found.label }}</span>
              <span v-if="asides?.[found.id]" data-step-aside class="text-muted-foreground group-hover:text-accent-foreground group-aria-[current=page]:text-accent-foreground ms-auto text-xs tabular-nums" :class="found.id === next && 'sr-only'">
                <span class="sr-only">, </span>{{ asides[found.id] }}
              </span>
              <span v-else-if="markOf(found, entry, staleRender)" class="text-muted-foreground group-hover:text-accent-foreground group-aria-[current=page]:text-accent-foreground ms-auto text-xs" :class="(found.id === next || markOf(found, entry, staleRender)!.quiet) && 'sr-only'">
                <span class="sr-only">, </span>{{ markOf(found, entry, staleRender)!.words }}
              </span>
              <span v-if="found.id === next" class="sr-only">, </span>
              <span v-if="found.id === next" data-step-next class="bg-primary text-primary-foreground ms-auto rounded-full px-2 text-xs font-semibold">next</span>
            </button>
            <p v-if="untickedOpen(found)" data-not-ticked class="text-muted-foreground flex items-center gap-2 ps-8 text-xs">
              Not in your steps
              <Button size="sm" variant="outline" :aria-label="`Add ${found.label} to your steps`" @click="emit('tick', found.id)">Add</Button>
            </p>
          </li>
        </ul>
      </section>
    </div>
    <Button v-if="advanced" variant="outline" size="sm" class="self-start" data-add-step @click="emit('palette')">+ Add a step</Button>
  </nav>
</template>
