<script setup lang="ts">
import { useId } from "vue";

import FeedbackAsk from "./feedback/FeedbackAsk.vue";
import ReadAs from "./reader/ReadAs.vue";

defineProps<{ draft: string; dirty: boolean; cursor: () => number }>();
const said = useId();
</script>

<template>
  <FeedbackAsk :draft="draft" :dirty="dirty" :said="said" :cursor="cursor" />
  <ReadAs :draft="draft" :dirty="dirty" :said="said" />
  <span v-if="dirty" :id="said" class="text-muted-foreground text-xs">Save first: the agent reads the saved file</span>
</template>
