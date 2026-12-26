<script setup lang="ts">
import FieldControl from "@/runs/FieldControl.vue";

import type { Options } from "./options";

const props = defineProps<{ options: Options; title: string }>();
const { values, problems, fields } = props.options;

function idOf(name: string, part = ""): string {
  return `retrieval-${props.options.kind}-${name}${part}`;
}
</script>

<template>
  <fieldset class="flex flex-col gap-3">
    <legend class="mb-1 font-semibold">{{ title }}</legend>
    <div v-for="field in fields" :key="field.name" :data-field="`${options.kind}-${field.name}`" class="flex flex-col gap-1">
      <label :for="idOf(field.name)" class="text-sm font-medium">{{ field.label }}</label>
      <FieldControl :id="idOf(field.name)" v-model="(values[field.name] as string)" :field="field" :describedby="idOf(field.name, '-help') + (problems[field.name] ? ` ${idOf(field.name, '-problem')}` : '')" :invalid="field.name in problems" :suggest="undefined" />
      <p :id="idOf(field.name, '-help')" class="text-muted-foreground text-xs">{{ field.help }}</p>
      <p v-if="problems[field.name]" :id="idOf(field.name, '-problem')" role="alert" class="text-destructive text-xs">{{ problems[field.name] }}</p>
    </div>
  </fieldset>
</template>
