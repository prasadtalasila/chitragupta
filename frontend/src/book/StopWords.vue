<script setup lang="ts">
import type { PipelineStop } from "@/api/generated/draft/spec/status";

import { STOP_MARKS } from "./marks";

defineProps<{ stop: PipelineStop }>();
</script>

<template>
  <section :aria-label="`Where ${stop.label} stands`" data-stop>
    <h3 class="font-semibold">{{ stop.label }} <span class="text-muted-foreground text-xs">({{ STOP_MARKS[stop.state].words }})</span></h3>
    <p v-if="stop.detail" data-detail class="whitespace-pre-line">{{ stop.detail }}</p>
  </section>
</template>
