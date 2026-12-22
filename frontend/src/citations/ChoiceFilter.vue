<script setup lang="ts">
import { computed, ref, watch } from "vue";

import type { Field } from "@/api/generated/corpus/citations";

import FilterField from "./FilterField.vue";
import FilterTick from "./FilterTick.vue";
import { fold, same, UNKNOWN } from "./filters";

const MANY = 12;

const props = defineProps<{ field: Field; total: number; values: readonly string[] }>();
const emit = defineEmits<{ set: [values: string[]] }>();
const find = ref("");
// A row taken away under the focus would drop it to the body, so an unticked one stays until the next find.
const unticked = ref<string[]>([]);
watch(find, () => (unticked.value = []));

const drawn = computed(() => props.values.filter((value) => same(value, UNKNOWN) || props.field.choices.some((choice) => same(choice.value, value))));
const ticked = (value: string) => props.values.some((each) => same(each, value));
const stays = (value: string) => ticked(value) || unticked.value.includes(value);
const listed = computed(() => props.field.choices.filter(({ value }) => stays(value) || fold(value).includes(fold(find.value.trim()))));
const lacking = computed(() => props.total - props.field.known);

function set(value: string, on: boolean): void {
  if (!on) unticked.value.push(value);
  emit("set", on ? [...drawn.value, value] : drawn.value.filter((each) => !same(each, value)));
}
</script>

<template>
  <FilterField :field="field" :total="total" :linked="drawn.length < values.length">
    <div class="flex w-full flex-col">
      <input v-if="field.choices.length > MANY" v-model="find" type="search" :aria-label="`Find in ${field.label}`" placeholder="Find a value…" class="border-input bg-background mb-1 h-8 w-full rounded-md border px-2 text-sm">
      <div :class="field.choices.length > MANY ? 'max-h-48 overflow-y-auto' : ''">
        <FilterTick v-for="choice in listed" :key="choice.value" :value="choice.value" :count="choice.count" :checked="ticked(choice.value)" @tick="set(choice.value, $event)" />
        <FilterTick v-if="lacking || stays(UNKNOWN)" :value="UNKNOWN" :count="lacking" :checked="ticked(UNKNOWN)" @tick="set(UNKNOWN, $event)" />
      </div>
    </div>
  </FilterField>
</template>
