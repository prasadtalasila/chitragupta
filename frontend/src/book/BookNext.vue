<script setup lang="ts">
import { RouterLink } from "vue-router";

import NextLine from "@/components/NextLine.vue";
import { Button } from "@/components/ui/button";

import { bookStageUrl, STAGE_NAMES } from "./stageUrl";
import type { StopNext } from "./stages";

defineProps<{ next: StopNext; book: string }>();
</script>

<!-- The slot is the stage's own button; with none, the line links to the stage the core names. -->
<template>
  <NextLine :said="next.said" :reasons="next.reasons">
    <slot>
      <Button v-if="next.stage" as-child class="min-h-11" data-next-go><RouterLink :to="bookStageUrl(next.stage, book)">{{ STAGE_NAMES[next.stage] }} ▸</RouterLink></Button>
    </slot>
  </NextLine>
</template>
