<script setup lang="ts">
import type { Field } from "@/api/generated/corpus/citations";

import { COUNT, declares, RETRACTED } from "./elements";
import { MARKS } from "./values";

defineProps<{ fields: readonly Field[] }>();
</script>

<template>
  <ul aria-label="Legend" class="text-muted-foreground flex shrink-0 flex-wrap items-center gap-x-3 gap-y-1 pt-2 text-xs">
    <li class="flex items-center gap-1"><span :class="['size-2', MARKS.corpus]" aria-hidden="true" />in corpus</li>
    <li class="flex items-center gap-1"><span :class="['size-2', MARKS.external]" aria-hidden="true" />outside</li>
    <li v-if="declares(fields, RETRACTED)" class="flex items-center gap-1"><span aria-hidden="true">✕</span><span>retracted</span></li>
    <li class="flex items-center gap-1"><span aria-hidden="true">→</span><span>cites</span></li>
    <li v-if="declares(fields, COUNT)">bigger = cited more</li>
  </ul>
</template>
