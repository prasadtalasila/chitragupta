<script setup lang="ts">
import { ref, useId, watch } from "vue";

export interface Field {
  label: string;
  hint: string;
  // One is a line; more is a box.
  rows: number;
  read: (text: string) => string;
  write: (text: string, typed: string) => string;
}

const props = defineProps<{ field: Field; text: string; readonly: boolean }>();
const emit = defineEmits<{ change: [text: string] }>();
const id = useId();
const typed = ref(props.field.read(props.text));
let mine = typed.value;

// What the card holds of the words can differ from the words, by a blank line at the end say: the box keeps what was
// typed until something else changes the card.
watch(
  () => props.field.read(props.text),
  (now) => {
    if (now !== mine) typed.value = mine = now;
  },
);

function write(): void {
  const text = props.field.write(props.text, typed.value);
  mine = props.field.read(text);
  if (text !== props.text) emit("change", text);
}
</script>

<template>
  <div class="flex flex-col gap-1.5 border-t pt-3">
    <label :for="id" class="font-semibold">{{ field.label }} <span v-if="field.hint" class="text-muted-foreground font-normal">· {{ field.hint }}</span></label>
    <component
      :is="field.rows === 1 ? 'input' : 'textarea'"
      :id="id"
      :value="typed"
      :rows="field.rows === 1 ? undefined : field.rows"
      :readonly="readonly"
      :data-section-field="field.label"
      class="border-input bg-background read-only:bg-muted w-full resize-y rounded-md border p-2"
      @input="(typed = ($event.target as HTMLTextAreaElement).value), write()"
    />
  </div>
</template>
