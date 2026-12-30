<script setup lang="ts">
import { computed, inject, useId } from "vue";

import FeedbackAsk from "./feedback/FeedbackAsk.vue";
import { READER } from "./reader/context";
import ReadAs from "./reader/ReadAs.vue";

defineProps<{ draft: string; dirty: boolean; cursor: () => number }>();
const said = useId();
const reader = inject(READER)!;
const last = computed(() => reader.states.map((one) => one.card));
</script>

<template>
  <FeedbackAsk :draft="draft" :dirty="dirty" :said="said" :cursor="cursor" />
  <ReadAs :draft="draft" :dirty="dirty" :said="said" :last="last" />
  <span v-if="dirty" :id="said" class="text-muted-foreground text-xs">Save first: the agent reads the saved file</span>
</template>
