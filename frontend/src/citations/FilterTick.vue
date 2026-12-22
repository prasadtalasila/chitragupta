<script setup lang="ts">
defineProps<{ value: string; count: number; checked: boolean }>();
const emit = defineEmits<{ tick: [on: boolean] }>();
</script>

<!-- On the narrow tier the label is the 44px target, and the box keeps its size. -->
<template>
  <label class="flex min-w-0 items-start gap-2 py-1 text-sm in-data-[tier=narrow]:min-h-11 in-data-[tier=narrow]:items-center">
    <input type="checkbox" class="mt-0.5 size-4 min-h-4! min-w-4! shrink-0" :checked="checked" @change="emit('tick', ($event.target as HTMLInputElement).checked)">
    <span data-value class="min-w-0 break-words">{{ value }}</span>
    <span class="text-muted-foreground text-xs leading-5 tabular-nums">{{ count }}</span>
  </label>
</template>
