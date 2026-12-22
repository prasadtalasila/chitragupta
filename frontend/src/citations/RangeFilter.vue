<script setup lang="ts">
import { computed, reactive, ref, useId } from "vue";

import type { Field } from "@/api/generated/corpus/citations";

import { useDelayed } from "./delayed";
import FilterField from "./FilterField.vue";
import FilterTick from "./FilterTick.vue";
import { type Bounds, boundsOf, same, UNKNOWN } from "./filters";

const ENDS = [["from", "min"], ["to", "max"]] as const;

const props = defineProps<{ field: Field; total: number; values: readonly string[] }>();
const emit = defineEmits<{ set: [values: string[]] }>();
const said = useId();
const text = reactive<Bounds>({ from: "", to: "" });
const bad = reactive({ from: false, to: false });
// A browser shows half a number while `value` is empty, so only new boxes take that text away.
const round = ref(0);

const lacking = computed(() => props.total - props.field.known);
const ranges = computed(() => props.values.filter((value) => !same(value, UNKNOWN)));
const unknown = computed(() => ranges.value.length < props.values.length);
const bounds = computed(() => (ranges.value.length === 1 ? boundsOf(ranges.value[0]!) : null));
const problem = computed(() => {
  if (bad.from || bad.to) return "Enter a number.";
  return text.from && text.to && Number(text.from) > Number(text.to) ? "From is above to." : "";
});

function draft(withUnknown = unknown.value): string[] | null {
  if (problem.value) return null;
  const range = text.from || text.to ? [`${text.from}..${text.to}`] : [];
  return withUnknown ? [...range, UNKNOWN] : range;
}

const { later, flush } = useDelayed({
  draft,
  held: () => props.values,
  send: (values) => emit("set", values),
  reset: () => {
    if (bad.from || bad.to) round.value += 1;
    Object.assign(text, bounds.value ?? { from: "", to: "" });
    Object.assign(bad, { from: false, to: false });
  },
});

function typed(end: keyof Bounds, event: Event): void {
  const input = event.target as HTMLInputElement;
  text[end] = input.value;
  bad[end] = input.validity.badInput;
  later();
}

function tick(on: boolean): void {
  emit("set", draft(on) ?? (on ? [...props.values, UNKNOWN] : ranges.value));
}
</script>

<template>
  <FilterField :field="field" :total="total" :linked="ranges.length > 0 && bounds === null">
    <template v-for="[end, limit] in ENDS" :key="`${end} ${round}`">
      <span v-if="end === 'to'" class="text-muted-foreground text-xs">to</span>
      <input
        type="number"
        step="any"
        :aria-label="`${field.label} ${end}`"
        :placeholder="String(field[limit] ?? '')"
        :value="text[end]"
        :aria-invalid="problem !== ''"
        :aria-describedby="problem ? said : undefined"
        class="border-input bg-background h-8 w-20 min-w-0 rounded-md border px-2 text-sm"
        @input="typed(end, $event)"
        @keydown.enter.prevent="flush"
        @blur="flush"
      >
    </template>
    <FilterTick v-if="lacking || unknown" :value="UNKNOWN" :count="lacking" :checked="unknown" @tick="tick" />
    <p v-if="problem" :id="said" role="status" class="text-destructive basis-full text-xs">{{ problem }}</p>
  </FilterField>
</template>
