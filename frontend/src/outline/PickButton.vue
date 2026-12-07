<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import UnavailableButton from "@/shell/UnavailableButton.vue";

import type { Outline } from "./useOutline";

// `blocked`: why this passage can never be picked, ahead of anything the outline says.
const props = defineProps<{ outline: Outline; blocked?: string | null }>();
const emit = defineEmits<{ pick: [] }>();
const why = computed(() => props.blocked ?? props.outline.why.value);
const label = computed(() => (props.outline.section.value ? `Pick → ${props.outline.section.value}` : "Pick"));
</script>

<template>
  <UnavailableButton v-if="why" :why="why" data-pick>{{ label }}</UnavailableButton>
  <Button v-else variant="outline" size="sm" data-pick :disabled="outline.busy.value" @click="emit('pick')">{{ label }}</Button>
</template>
