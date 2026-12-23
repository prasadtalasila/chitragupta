<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { dayOf } from "@/lib/day";

defineProps<{ at: string; changed: boolean }>();
const emit = defineEmits<{ again: [] }>();
</script>

<template>
  <div data-saved-banner :class="['flex flex-wrap items-center gap-2 rounded-md px-3 py-2', changed ? 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-100' : 'bg-muted/50']">
    <p class="me-auto">Saved {{ dayOf(at) }}.<template v-if="changed"> The corpus has changed since, so the results and summary may be out of date.</template></p>
    <Button size="sm" variant="outline" class="text-foreground" @click="emit('again')">Run again</Button>
  </div>
</template>
