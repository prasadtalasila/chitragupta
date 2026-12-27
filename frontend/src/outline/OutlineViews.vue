<script setup lang="ts">
import ToggleButton from "@/components/ToggleButton.vue";
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { NEEDS_WIDTH } from "@/workspace/modes";

import { drawn, type View, viewsOf } from "./views";

const view = defineModel<View>({ required: true });
defineProps<{ half?: boolean; sectionsLast?: boolean }>();
// Before the view changes, while what is on show can still be read.
const emit = defineEmits<{ press: [next: View, event: MouseEvent] }>();

function choose(next: View, event: MouseEvent): void {
  emit("press", next, event);
  view.value = next;
}
</script>

<template>
  <div role="group" aria-label="Show the outline as" class="flex flex-wrap gap-1">
    <template v-for="[value, label] in viewsOf(sectionsLast)" :key="value">
      <UnavailableButton v-if="value === 'split' && half" :why="NEEDS_WIDTH" :data-outline-view="value">{{ label }}</UnavailableButton>
      <ToggleButton v-else :pressed="drawn(view, half) === value" :data-outline-view="value" @click="choose(value, $event)">{{ label }}</ToggleButton>
    </template>
  </div>
</template>
