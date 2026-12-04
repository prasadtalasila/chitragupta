<script setup lang="ts">
import { computed } from "vue";

import ActionButton from "./ActionButton.vue";
import { type ActionId, actionsAt } from "./actions";

const props = defineProps<{ where: string; busy: Partial<Record<ActionId, boolean>>; off?: readonly ActionId[] }>();
const emit = defineEmits<{ run: [id: ActionId] }>();
const shown = computed(() => actionsAt(props.where));
</script>

<template>
  <div role="group" aria-label="Actions" class="flex flex-wrap gap-2 border-t pt-3">
    <ActionButton v-for="found in shown" :key="found.id" :action="found" :busy="busy[found.id]" :off="off?.includes(found.id)" @run="emit('run', found.id)" />
  </div>
</template>
