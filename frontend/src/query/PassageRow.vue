<script setup lang="ts">
import { computed } from "vue";

import { matches } from "@/search/matches";
import MarkedText from "@/search/MarkedText.vue";

import type { Passage } from "./words";

const props = defineProps<{ passage: Passage; terms: readonly string[]; ticked: boolean }>();
const emit = defineEmits<{ toggle: [] }>();
const spans = computed(() => matches(props.passage.text, props.terms));
</script>

<template>
  <li class="flex items-start gap-2">
    <input
      v-if="passage.pickable"
      type="checkbox"
      :checked="ticked"
      :aria-label="`Tick passage ${passage.number}, ${passage.citekey}`"
      class="mt-1 size-4 shrink-0"
      @change="emit('toggle')"
    >
    <p data-query-passage class="min-w-0 border-s-2 ps-3 break-words"><MarkedText :text="passage.text" :spans="spans" /><span v-if="passage.page !== null" class="text-muted-foreground ms-1 text-xs whitespace-nowrap">{{ ` p. ${passage.page}` }}</span></p>
  </li>
</template>
