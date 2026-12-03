<script setup lang="ts">
import { ToggleGroupItem, ToggleGroupRoot } from "reka-ui";
import { onMounted, ref, watch } from "vue";

import { getLedger } from "@/api/corpus";
import type { CollectionEntry } from "@/api/generated/corpus/ledger";
import { useExplorer } from "@/composables/useExplorer";
import { statusWord } from "@/corpus/labels";
import { useStatusStore } from "@/stores/status";

import type { Field } from "./query";

const FIELD_NAMES: readonly [Field, string][] = [["all", "All"], ["citekey", "Citekey"], ["author", "Author"], ["title", "Title"]];

const { explorer, change } = useExplorer();
const status = useStatusStore();
const text = ref(explorer.query.q);
const collections = ref<CollectionEntry[]>([]);

watch(() => explorer.query.q, (q) => (text.value = q));

function typed(value: string): void {
  text.value = value;
  void change({ q: value, sort: value.trim() ? "match" : "citekey", desc: false, sel: null });
}

function chose(name: "status" | "collection", event: Event): void {
  void change({ [name]: (event.target as HTMLSelectElement).value || null, sel: null });
}

// The collections listed once; the page sends the one chosen and the server filters.
onMounted(async () => {
  try {
    const found = await getLedger({ collections: true });
    if (found.view === "collections") collections.value = found.collections;
  } catch {
    // The filter offers no collections; the list says why it failed, if it did.
  }
});
</script>

<template>
  <div role="search" aria-label="Search the corpus by field" class="flex shrink-0 flex-wrap items-center gap-2 pb-2">
    <input
      type="search"
      aria-label="Find papers"
      placeholder="Find papers: citekey, author or title"
      :value="text"
      class="border-input bg-background h-8 min-w-48 flex-1 rounded-md border px-2 text-sm"
      @input="typed(($event.target as HTMLInputElement).value)"
    >
    <ToggleGroupRoot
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
    <label class="flex items-center gap-1 text-xs">
      Status
      <select class="border-input bg-background h-8 rounded-md border px-2 text-sm" :value="explorer.query.status ?? ''" @change="chose('status', $event)">
        <option value="">All</option>
        <option v-for="(count, name) in status.summary?.counts ?? {}" :key="name" :value="name">{{ statusWord(name) }} ({{ count }})</option>
      </select>
    </label>
    <label v-if="collections.length" class="flex items-center gap-1 text-xs">
      Collection
      <select class="border-input bg-background h-8 rounded-md border px-2 text-sm" :value="explorer.query.collection ?? ''" @change="chose('collection', $event)">
        <option value="">All</option>
        <option v-for="entry in collections" :key="entry.slug" :value="entry.slug">{{ entry.display }} ({{ entry.papers }})</option>
      </select>
    </label>
  </div>
</template>
