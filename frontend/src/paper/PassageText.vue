<script setup lang="ts">
import { computed } from "vue";

import MarkedText from "@/search/MarkedText.vue";
import { useSearchStore } from "@/stores/search";

const props = defineProps<{ text: string; index: number }>();
const search = useSearchStore();
const marks = computed(() => search.marksAt("paper", props.index));
</script>

<!-- Text, never markup. The one place a passage's text renders. -->
<template>
  <p class="max-w-(--reader-measure) whitespace-pre-wrap wrap-anywhere"><MarkedText :text="text" v-bind="marks" /></p>
</template>
