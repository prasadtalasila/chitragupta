<script setup lang="ts">
import { X } from "lucide-vue-next";
import { nextTick, ref } from "vue";

import { useCitationsStore } from "@/stores/citations";

import { type Filtered, wordOf } from "./filters";

defineProps<{ filtered: readonly Filtered[] }>();
const emit = defineEmits<{ last: [] }>();
const citations = useCitationsStore();
const list = ref<HTMLElement | null>(null);

function textOf({ label, kind, values }: Filtered): string {
  const words = values.filter(Boolean).map((value) => wordOf(kind, value));
  return words.length ? `${label}: ${words.join(" or ")}` : label;
}

async function remove(expressions: readonly string[], index: number): Promise<void> {
  citations.dropFilters(expressions);
  await nextTick();
  const next = list.value!.querySelectorAll("button")[index];
  if (next) next.focus();
  else emit("last");
}
</script>

<template>
  <ul ref="list" class="contents">
    <li v-for="(each, index) in filtered" :key="each.name" data-chip class="bg-muted flex max-w-full items-center gap-1 rounded-full ps-3 pe-1">
      <span data-chip-text class="truncate" :title="textOf(each)">{{ textOf(each) }}</span>
      <button type="button" class="hover:bg-background flex size-6 shrink-0 items-center justify-center rounded-full" :aria-label="`Remove ${each.label}`" @click="remove(each.expressions, index)"><X aria-hidden="true" class="size-3" /></button>
    </li>
  </ul>
</template>
