<script setup lang="ts">
import { computed } from "vue";

import type { VerbatimRow } from "./context";
import { badge, pages } from "./labels";

const props = defineProps<{ row: VerbatimRow }>();
const shown = computed(() => badge(props.row.card));
</script>

<template>
  <span class="truncate font-semibold">{{ row.card.citekey }} · {{ pages(row.card) }}</span>
  <span :class="['ms-auto shrink-0 rounded px-1 font-medium', shown.tone]">{{ shown.text }}</span>
</template>
