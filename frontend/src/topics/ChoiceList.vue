<script setup lang="ts" generic="T extends string">
import { ref } from "vue";

export interface Choice<V> {
  value: V;
  title: string;
  hint: string;
  mark: string;
}

const props = defineProps<{ name: string; items: readonly Choice<T>[]; chosen: readonly T[]; set: (value: T, on: boolean) => boolean }>();
const refused = ref(false);

function changed(value: T, event: Event): void {
  const box = event.target as HTMLInputElement;
  refused.value = !props.set(value, box.checked);
  if (refused.value) box.checked = true;
}
</script>

<template>
  <fieldset :data-choices="name">
    <legend class="mb-1 text-sm font-semibold">{{ name }}</legend>
    <label v-for="item in items" :key="item.value" class="flex items-start gap-2 py-1 text-sm">
      <input type="checkbox" class="mt-1 size-4 shrink-0" :checked="chosen.includes(item.value)" :data-choice="item.value" @change="changed(item.value, $event)">
      <span :class="['mt-1.5 shrink-0', item.mark]" aria-hidden="true" />
      <span>{{ item.title }}<span class="text-muted-foreground block text-xs">{{ item.hint }}</span></span>
    </label>
    <p v-if="refused" role="status" class="text-muted-foreground mt-1 text-xs">One stays on: an empty canvas would read as an empty corpus.</p>
  </fieldset>
</template>
