<script setup lang="ts">
import { itemsOf, proseOf, setItems, setSection, setTitle, titleOf } from "./cardText";
import SectionField, { type Field } from "./SectionField.vue";
import TermChips from "./TermChips.vue";

defineProps<{ text: string; readonly: boolean }>();
const emit = defineEmits<{ change: [text: string] }>();

function prose(label: string, hint: string, rows: number): Field {
  return { label, hint, rows, read: (text) => proseOf(text, label), write: (text, typed) => setSection(text, label, typed) };
}

function points(label: string): Field {
  return { label, hint: "one per line", rows: 3, read: (text) => itemsOf(text, label).join("\n"), write: (text, typed) => setItems(text, label, typed) };
}

const FIRST: readonly Field[] = [{ label: "Title", hint: "", rows: 1, read: titleOf, write: setTitle }, prose("Reader", "who they are, what they want, what loses them", 5)];
const LAST: readonly Field[] = [points("Say which meaning is intended"), points("Start from"), points("Wrong beliefs"), prose("By chapter", "free text, with ### before each chapter's name", 5)];
</script>

<template>
  <div class="flex flex-col gap-4" data-card-sections>
    <SectionField v-for="field in FIRST" :key="field.label" :field="field" :text="text" :readonly="readonly" @change="emit('change', $event)" />
    <TermChips list="free" hint="the reader works with these" :text="text" :readonly="readonly" @change="emit('change', $event)" />
    <TermChips list="remind" hint="the reader has met these" :text="text" :readonly="readonly" @change="emit('change', $event)" />
    <TermChips list="explain" hint="new to the reader" :text="text" :readonly="readonly" @change="emit('change', $event)" />
    <SectionField v-for="field in LAST" :key="field.label" :field="field" :text="text" :readonly="readonly" @change="emit('change', $event)" />
  </div>
</template>
