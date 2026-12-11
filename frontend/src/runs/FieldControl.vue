<script setup lang="ts">
import type { Field } from "./fields";

const value = defineModel<string>({ required: true });
defineProps<{ field: Field; id: string; describedby: string; invalid: boolean; suggest: string | undefined; label?: string }>();
</script>

<template>
  <select
    v-if="field.choices"
    :id="id"
    v-model="value"
    :aria-label="label"
    :aria-describedby="describedby"
    :aria-required="field.required || undefined"
    :aria-invalid="invalid || undefined"
    class="border-input bg-background h-9 rounded-md border px-2 text-sm"
  >
    <option v-if="!field.words" value="">{{ field.required ? "Choose one" : "Default" }}</option>
    <option v-for="choice in field.choices" :key="choice" :value="choice">{{ field.words?.[choice] ?? choice }}</option>
  </select>
  <input
    v-else
    :id="id"
    v-model="value"
    type="text"
    :inputmode="field.kind === 'int' ? 'numeric' : field.kind === 'float' ? 'decimal' : undefined"
    :list="suggest"
    :autocomplete="suggest ? 'off' : undefined"
    :aria-label="label"
    :aria-describedby="describedby"
    :aria-required="field.required || undefined"
    :aria-invalid="invalid || undefined"
    :class="field.kind === 'path' && 'font-mono text-xs'"
    class="border-input bg-background h-9 min-w-0 rounded-md border px-2 text-sm"
  >
</template>
