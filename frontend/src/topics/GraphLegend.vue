<script setup lang="ts">
import { ORIGINS } from "./query";
import { SWATCH } from "./origins";
</script>

<template>
  <ul aria-label="Legend" class="text-muted-foreground flex flex-wrap items-center gap-x-3 gap-y-1 pt-2 text-xs">
    <li class="flex items-center gap-1"><span class="border-muted-foreground w-5 border-t" aria-hidden="true" />shares papers</li>
    <li class="flex items-center gap-1"><span class="border-muted-foreground w-5 border-t border-dashed" aria-hidden="true" />semantically near</li>
    <li v-for="origin in ORIGINS" :key="origin" class="flex items-center gap-1"><span :class="['size-2 rounded-full', SWATCH[origin]]" aria-hidden="true" />{{ origin }}</li>
    <li class="flex items-center gap-1"><span class="bg-muted-foreground size-2 rotate-45" aria-hidden="true" />paper (double-click a topic)</li>
    <li class="flex items-center gap-1"><span class="bg-mark-current size-2 rotate-45" aria-hidden="true" />paper in more than one opened topic</li>
  </ul>
</template>
