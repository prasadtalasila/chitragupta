<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { HELD_ID } from "@/workspace/hold";

// Drawn beside the text, never inside it, whose blocks are patched in from rendered HTML. `held`: the agent holds the draft.
defineProps<{ held?: boolean; line: number; top: number; left: number | null; heading: boolean }>();
const emit = defineEmits<{ edit: [line: number]; back: [] }>();
</script>

<template>
  <Button
    data-edit-chosen
    size="sm"
    variant="outline"
    :aria-disabled="held || undefined"
    :aria-describedby="held ? HELD_ID : undefined"
    :class="['bg-background aria-disabled:text-muted-foreground absolute h-7 px-2 shadow-sm transition-none', left === null && (heading ? 'right-15' : 'right-3')]"
    :style="{ top: `${top}px`, left: left === null ? undefined : `${left}px` }"
    @click="emit('edit', line)"
    @keydown.shift.tab.exact.prevent="emit('back')"
  >Edit here</Button>
</template>
