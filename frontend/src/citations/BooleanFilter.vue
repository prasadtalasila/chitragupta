<script setup lang="ts">
import { computed } from "vue";

import type { Field } from "@/api/generated/corpus/citations";

import FilterField from "./FilterField.vue";
import { UNKNOWN, wordOf } from "./filters";

const ANSWERS = [["true", "yes"], ["false", "no"], [UNKNOWN, UNKNOWN]] as const;

const props = defineProps<{ field: Field; total: number; values: readonly string[] }>();
const emit = defineEmits<{ set: [values: string[]] }>();

// Null for a filter with no option here: the select then shows none, so that any one of them is a change.
const chosen = computed(() => {
  if (!props.values.length) return "";
  const word = props.values.length === 1 ? wordOf("boolean", props.values[0]!) : null;
  return ANSWERS.find((answer) => answer[1] === word)?.[0] ?? null;
});

function set(event: Event): void {
  const { value } = event.target as HTMLSelectElement;
  emit("set", value ? [value] : []);
}
</script>

<template>
  <FilterField :field="field" :total="total" :linked="chosen === null">
    <select :aria-label="field.label" :value="chosen ?? 'link'" class="border-input bg-background h-8 rounded-md border px-2 text-sm" @change="set">
      <option value="">any</option>
      <option v-for="[value, word] in ANSWERS" :key="value" :value="value">{{ word }}</option>
    </select>
  </FilterField>
</template>
