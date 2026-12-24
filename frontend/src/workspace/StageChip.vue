<script setup lang="ts">
import type { StepsEntry } from "@/api/generated/draft/dossier/status";

import { STAGE_NAMES } from "./catalogue";

defineProps<{ stage: NonNullable<StepsEntry["stage"]> }>();
</script>

<template>
  <span data-stage-chip :data-stage="stage" class="bg-skeleton text-skeleton-foreground shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold"><span class="sr-only">Stage: </span>{{ STAGE_NAMES[stage] }}</span>
</template>
