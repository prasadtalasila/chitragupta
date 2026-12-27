<script setup lang="ts">
import ToggleButton from "@/components/ToggleButton.vue";
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { HELD_ID } from "@/workspace/hold";
import { NEEDS_WIDTH } from "@/workspace/modes";

import { drawn, type View, viewsOf } from "./views";

const view = defineModel<View>({ required: true });
// `held`: the agent holds the draft, and the line under HELD_ID says so.
const props = defineProps<{ half?: boolean; held?: boolean; sectionsLast?: boolean }>();
// Before the view changes, while what is on show can still be read.
const emit = defineEmits<{ press: [next: View, event: MouseEvent] }>();

const shut = (value: View) => props.held && (value === "edit" || value === "split");

function choose(next: View, event: MouseEvent): void {
  if (shut(next)) return;
  emit("press", next, event);
  view.value = next;
}
</script>

<template>
  <div role="group" aria-label="Show the outline as" class="flex flex-wrap gap-1">
    <template v-for="[value, label] in viewsOf(sectionsLast)" :key="value">
      <UnavailableButton v-if="value === 'split' && half && !held" :why="NEEDS_WIDTH" :data-outline-view="value">{{ label }}</UnavailableButton>
      <ToggleButton v-else class="aria-disabled:opacity-50" :aria-disabled="shut(value) || undefined" :aria-describedby="shut(value) ? HELD_ID : undefined" :pressed="drawn(view, half, held) === value" :data-outline-view="value" @click="choose(value, $event)">{{ label }}</ToggleButton>
    </template>
  </div>
</template>
