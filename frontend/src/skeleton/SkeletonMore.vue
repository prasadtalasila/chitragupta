<script setup lang="ts">
import { ref } from "vue";

import { SAVE_FIRST } from "@/carry/labels";
import RunsView from "@/runs/RunsView.vue";
import type { Run } from "@/workspace/catalogue";

const STAGE: Run = "POST /api/draft/dossier/stage";

defineProps<{ draft: string; dirty: boolean }>();
const emit = defineEmits<{ wrote: [] }>();
const more = ref(false);
</script>

<template>
  <details data-skeleton-more class="shrink-0 text-sm" @toggle="more = ($event.target as HTMLDetailsElement).open">
    <summary class="w-fit cursor-pointer">More</summary>
    <fieldset v-if="more" :disabled="dirty" :aria-describedby="dirty ? 'stage-waits' : undefined" class="mt-2 max-w-md">
      <p v-if="dirty" id="stage-waits" class="text-muted-foreground pb-2 text-xs">{{ SAVE_FIRST }}</p>
      <RunsView :runs="[STAGE]" :fixed="{ draft }" title="Skeleton stage" @wrote="emit('wrote')" />
    </fieldset>
  </details>
</template>
