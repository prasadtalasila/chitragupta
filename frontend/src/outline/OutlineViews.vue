<script setup lang="ts">
import ToggleButton from "@/components/ToggleButton.vue";
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { NEEDS_WIDTH } from "@/workspace/modes";

import { drawn, type View, viewsOf } from "./views";

const view = defineModel<View>({ required: true });
defineProps<{ half?: boolean; sectionsLast?: boolean }>();
</script>

<template>
  <div role="group" aria-label="Show the outline as" class="flex flex-wrap gap-1">
    <template v-for="[value, label] in viewsOf(sectionsLast)" :key="value">
      <UnavailableButton v-if="value === 'split' && half" :why="NEEDS_WIDTH" :data-outline-view="value">{{ label }}</UnavailableButton>
      <ToggleButton v-else :pressed="drawn(view, half) === value" :data-outline-view="value" @click="view = value">{{ label }}</ToggleButton>
    </template>
  </div>
</template>
