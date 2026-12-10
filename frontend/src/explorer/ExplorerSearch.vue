<script setup lang="ts">
import { ToggleGroupItem, ToggleGroupRoot } from "reka-ui";
import { computed, onMounted, ref, watch } from "vue";

import { useExplorer } from "@/composables/useExplorer";
import { statusWord } from "@/corpus/labels";
import { useStatusStore } from "@/stores/status";

import type { Field } from "./query";

const FIELD_NAMES: readonly [Field, string][] = [["all", "All"], ["citekey", "Citekey"], ["author", "Author"], ["title", "Title"]];

// `query`: whether the search box and its fields show; the Ledger lists every paper and filters only.
withDefaults(defineProps<{ query?: boolean }>(), { query: true });
const { explorer, change } = useExplorer();
const status = useStatusStore();
const text = ref(explorer.query.q);
const chosen = computed(() => {
  const found = explorer.collections?.find((entry) => entry.slug === explorer.query.collection);
  return found ? `${found.display} (${found.papers})` : "All";
});

watch(() => explorer.query.q, (q) => (text.value = q));

function typed(value: string): void {
  text.value = value;
  void change({ q: value, sort: value.trim() ? "match" : "citekey", desc: false, sel: null });
}

function chose(name: "status" | "collection", event: Event): void {
  void change({ [name]: (event.target as HTMLSelectElement).value || null, sel: null });
}

// The page sends the collection chosen and the server filters.
onMounted(() => void explorer.loadCollections());
</script>

<template>
  <div :role="query ? 'search' : 'group'" :aria-label="query ? 'Search the corpus by field' : 'Filter the ledger'" class="flex shrink-0 flex-wrap items-center gap-2 pb-2">
    <input
      v-if="query"
      type="search"
      aria-label="Find papers"
      placeholder="Find papers: citekey, author or title"
      :value="text"
      class="border-input bg-background h-8 min-w-48 flex-1 rounded-md border px-2 text-sm"
      @input="typed(($event.target as HTMLInputElement).value)"
    >
    <ToggleGroupRoot
      v-if="query"
      type="single"
      aria-label="Search in"
      :model-value="explorer.query.in"
      class="flex rounded-md border"
      @update:model-value="(value) => value && change({ in: value as Field, sel: null })"
    >
      <ToggleGroupItem
        v-for="[value, label] in FIELD_NAMES"
        :key="value"
        :value="value"
        class="data-[state=on]:bg-accent h-8 px-2 text-xs first:rounded-s-md last:rounded-e-md"
      >{{ label }}</ToggleGroupItem>
    </ToggleGroupRoot>
    <label class="flex basis-full items-center gap-1 text-xs">
      Status
      <select class="border-input bg-background h-8 rounded-md border px-2 text-sm" :value="explorer.query.status ?? ''" @change="chose('status', $event)">
        <option value="">All</option>
        <option v-for="(count, name) in status.summary?.counts ?? {}" :key="name" :value="name">{{ statusWord(name) }} ({{ count }})</option>
      </select>
    </label>
    <label v-if="explorer.collections?.length" class="flex min-w-0 basis-full items-center gap-1 text-xs">
      Collection
      <select class="border-input bg-background h-8 w-full min-w-0 truncate rounded-md border px-2 text-sm" :title="chosen" :value="explorer.query.collection ?? ''" @change="chose('collection', $event)">
        <option value="">All</option>
        <option v-for="entry in explorer.collections" :key="entry.slug" :value="entry.slug">{{ entry.display }} ({{ entry.papers }})</option>
      </select>
    </label>
  </div>
</template>
