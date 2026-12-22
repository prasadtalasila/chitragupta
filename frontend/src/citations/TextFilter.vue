<script setup lang="ts">
import { computed, ref } from "vue";

import type { Field } from "@/api/generated/corpus/citations";

import { useDelayed } from "./delayed";
import FilterField from "./FilterField.vue";
import { fold, KNOWN, MAX_TEXT, UNKNOWN } from "./filters";

const props = defineProps<{ field: Field; total: number; values: readonly string[] }>();
const emit = defineEmits<{ set: [values: string[]] }>();
const text = ref("");

const keyword = computed(() => [KNOWN, UNKNOWN].find((word) => props.values.length === 1 && word === fold(props.values[0]!)));
const linked = computed(() => props.values.length > 1 || props.values[0] === "");

const { later, flush } = useDelayed({
  draft: () => (text.value.trim() ? [text.value.trim()] : []),
  held: () => props.values,
  send: (values) => emit("set", values),
  reset: () => (text.value = linked.value || keyword.value ? "" : (props.values[0] ?? "")),
});

function typed(event: Event): void {
  text.value = (event.target as HTMLInputElement).value;
  later();
}

function set(event: Event): void {
  const { value } = event.target as HTMLSelectElement;
  emit("set", value ? [value] : []);
}
</script>

<template>
  <FilterField :field="field" :total="total" :linked="linked">
    <input
      type="text"
      autocomplete="off"
      placeholder="contains…"
      :aria-label="`${field.label} contains`"
      :maxlength="MAX_TEXT - field.name.length - 1"
      :value="text"
      class="border-input bg-background h-8 w-0 min-w-24 flex-1 rounded-md border px-2 text-sm"
      @input="typed"
      @keydown.enter.prevent="flush"
      @blur="flush"
    >
    <select :aria-label="`${field.label}: any, known or unknown`" :value="linked ? 'link' : (keyword ?? '')" class="border-input bg-background h-8 rounded-md border px-1 text-sm" @change="set">
      <option value="">any</option>
      <option :value="KNOWN">{{ KNOWN }}</option>
      <option :value="UNKNOWN">{{ UNKNOWN }}</option>
    </select>
  </FilterField>
</template>
