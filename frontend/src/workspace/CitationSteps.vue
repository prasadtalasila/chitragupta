<script setup lang="ts">
import { Button } from "@/components/ui/button";

defineProps<{ citekey: string; lines: readonly number[]; at: number }>();
const emit = defineEmits<{ step: [index: number] }>();
</script>

<template>
  <p v-if="!lines.length" data-not-cited role="status" class="text-muted-foreground shrink-0 text-xs">{{ citekey }} is not cited in this draft.</p>
  <div v-else data-citation-steps role="group" :aria-label="`Citations of ${citekey}`" class="flex shrink-0 items-center gap-1 text-xs">
    <span aria-live="polite">Citation {{ at + 1 }} of {{ lines.length }}</span>
    <Button size="sm" variant="outline" class="aria-disabled:opacity-50" :aria-label="`Previous citation of ${citekey}`" :aria-disabled="at === 0" @click="at > 0 && emit('step', at - 1)">▲</Button>
    <Button size="sm" variant="outline" class="aria-disabled:opacity-50" :aria-label="`Next citation of ${citekey}`" :aria-disabled="at === lines.length - 1" @click="at < lines.length - 1 && emit('step', at + 1)">▼</Button>
  </div>
</template>
