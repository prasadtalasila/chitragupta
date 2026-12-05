<script setup lang="ts" generic="T extends string">
import { ChevronDown } from "lucide-vue-next";
import { computed, ref } from "vue";

import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

export interface Choice<V> {
  value: V;
  title: string;
  hint: string;
  mark: string;
}

const props = defineProps<{ name: string; noun: string; items: readonly Choice<T>[]; chosen: readonly T[]; set: (value: T, on: boolean) => boolean }>();
const refused = ref(false);

// Said while shut, so the reader learns what is on without opening it.
const summary = computed(() => {
  if (props.chosen.length === props.items.length) return props.items.length === 2 ? "both" : `all ${props.items.length} ${props.noun}`;
  const off = props.items.filter((item) => !props.chosen.includes(item.value));
  if (off.length === 1 && props.items.length > 2) return `all but ${off[0]!.title}`;
  return `${props.items.filter((item) => props.chosen.includes(item.value)).map((item) => item.title).join(", ")} only`;
});

function changed(value: T, event: Event): void {
  const box = event.target as HTMLInputElement;
  refused.value = !props.set(value, box.checked);
  if (refused.value) box.checked = true;
}
</script>

<template>
  <Popover @update:open="refused = false">
    <PopoverTrigger as-child>
      <Button variant="outline" size="sm" :data-picker="name">{{ name }}: {{ summary }}<ChevronDown aria-hidden="true" /></Button>
    </PopoverTrigger>
    <PopoverContent align="start" class="w-72 p-2">
      <fieldset>
        <legend class="mb-1 text-xs font-semibold">{{ name }}</legend>
        <label v-for="item in items" :key="item.value" class="flex items-start gap-2 py-1 text-sm">
          <input type="checkbox" class="mt-1 size-4" :checked="chosen.includes(item.value)" :data-choice="item.value" @change="changed(item.value, $event)">
          <span :class="['mt-1.5 shrink-0', item.mark]" aria-hidden="true" />
          <span>{{ item.title }}<span class="text-muted-foreground block text-xs">{{ item.hint }}</span></span>
        </label>
      </fieldset>
      <p v-if="refused" role="status" class="text-muted-foreground mt-1 text-xs">One stays on: an empty canvas would read as an empty corpus.</p>
    </PopoverContent>
  </Popover>
</template>
