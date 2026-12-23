<script setup lang="ts">
import { computed } from "vue";

import MarkedText from "@/search/MarkedText.vue";
import { useMarksStore } from "@/stores/marks";

const props = defineProps<{ text: string; index: number }>();
const store = useMarksStore();
const marks = computed(() => store.marksAt(props.index));
</script>

<!-- Text, never markup. The one place a passage's text renders, but for an equation KaTeX typesets (FormulaText). -->
<template>
  <p class="max-w-(--reader-measure) whitespace-pre-wrap wrap-anywhere"><MarkedText :text="text" v-bind="marks" /></p>
</template>
