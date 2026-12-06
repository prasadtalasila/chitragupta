<script setup lang="ts">
import { computed } from "vue";

import ActionButton from "./ActionButton.vue";
import { type ActionId, actionsAt } from "./actions";

const props = defineProps<{ where: string; busy: Partial<Record<ActionId, boolean>>; off?: readonly ActionId[]; hidden?: readonly ActionId[]; top?: boolean }>();
const emit = defineEmits<{ run: [id: ActionId] }>();
// `hidden`: an action with nothing to act on, such as a recheck with no filed baseline.
const shown = computed(() => actionsAt(props.where).filter((found) => !props.hidden?.includes(found.id)));
</script>

<template>
  <div role="group" aria-label="Actions" :class="['flex flex-wrap gap-2', top ? 'border-b pb-3' : 'border-t pt-3']">
    <ActionButton v-for="found in shown" :key="found.id" :action="found" :busy="busy[found.id]" :off="off?.includes(found.id)" @run="emit('run', found.id)" />
  </div>
</template>
