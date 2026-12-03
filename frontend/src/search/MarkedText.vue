<script setup lang="ts">
import { computed } from "vue";

import { segments, type Span } from "./matches";

const props = withDefaults(defineProps<{ text: string; spans?: readonly Span[]; current?: number | null }>(), {
  spans: () => [],
  current: null,
});
const parts = computed(() => segments(props.text, props.spans, props.current));
</script>

<!-- Text, never markup: a mark is an element around text, so text holding "<" stays text. On one line: it renders inside pre-wrap. -->
<template><template v-for="(part, index) in parts" :key="index"><mark v-if="part.mark" data-mark :aria-current="part.current || undefined" class="text-foreground rounded-xs" :class="part.current ? 'bg-mark-current outline-foreground outline-1' : 'bg-mark'">{{ part.text }}</mark><template v-else>{{ part.text }}</template></template></template>
