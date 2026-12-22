<script setup lang="ts">
import { useId } from "vue";

import type { Field } from "@/api/generated/corpus/citations";

defineProps<{ field: Field; total: number; linked: boolean }>();
const id = useId();
</script>

<template>
  <div role="group" :aria-labelledby="id" :data-filter="field.kind" class="grid grid-cols-[7rem_minmax(0,1fr)] gap-x-3 text-sm">
    <div class="pt-1.5">
      <p :id="id" class="break-words">{{ field.label }}</p>
      <p class="text-muted-foreground text-xs tabular-nums">{{ field.known }} of {{ total }}</p>
    </div>
    <div class="flex min-w-0 flex-wrap items-center gap-2">
      <p v-if="linked" class="text-muted-foreground basis-full text-xs">set by a link</p>
      <slot />
    </div>
  </div>
</template>
