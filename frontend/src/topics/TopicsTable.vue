<script setup lang="ts">
import { ChevronDown, ChevronRight } from "lucide-vue-next";
import { computed, ref } from "vue";

import { type Column, useTopicsStore } from "@/stores/topics";

import { SWATCH } from "./origins";
import { groupRows } from "./rows";

const COLUMNS: readonly { column: Column; title: string; numeric?: boolean }[] = [
  { column: "topic", title: "Topic" },
  { column: "papers", title: "Papers", numeric: true },
  { column: "origin", title: "Origin" },
  { column: "role", title: "Role" },
  { column: "links", title: "Links", numeric: true },
];

const topics = useTopicsStore();
const folded = ref<string[]>([]);
const groups = computed(() => {
  const graph = topics.graph.value!;
  const cut = topics.cut.value?.groups ?? [{ label: "All topics", members: graph.topics.map((topic) => topic.label) }];
  return groupRows(graph, cut, topics.settings.families, topics.settings.q, topics.sort);
});

function sortBy(column: Column): void {
  topics.sort = { column, desc: topics.sort.column === column ? !topics.sort.desc : false };
}

function ariaSort(column: Column): "ascending" | "descending" | "none" {
  if (topics.sort.column !== column) return "none";
  return topics.sort.desc ? "descending" : "ascending";
}

function fold(label: string): void {
  folded.value = folded.value.includes(label) ? folded.value.filter((one) => one !== label) : [...folded.value, label];
}
</script>

<template>
  <table data-topic-table class="w-full text-sm [&_td]:px-2 [&_th]:px-2">
    <caption class="sr-only">Topics, grouped by the Groups cut</caption>
    <thead class="text-muted-foreground text-xs">
      <tr>
        <th v-for="col in COLUMNS" :key="col.column" scope="col" :aria-sort="ariaSort(col.column)" :class="col.numeric ? 'text-end' : 'text-start'">
          <button type="button" class="hover:text-foreground py-1" :data-sort="col.column" @click="sortBy(col.column)">{{ col.title }}</button>
        </th>
      </tr>
    </thead>
    <tbody v-for="group in groups" :key="group.label" :data-group="group.label">
      <tr class="bg-muted">
        <th :colspan="COLUMNS.length" scope="rowgroup" class="text-start text-xs font-semibold">
          <button type="button" class="flex items-center gap-1 py-1" :aria-expanded="!folded.includes(group.label)" @click="fold(group.label)">
            <ChevronRight v-if="folded.includes(group.label)" class="size-3" aria-hidden="true" />
            <ChevronDown v-else class="size-3" aria-hidden="true" />
            {{ group.label }} · {{ group.rows.length }} topic{{ group.rows.length === 1 ? "" : "s" }}
          </button>
        </th>
      </tr>
      <template v-if="!folded.includes(group.label)">
        <tr v-for="row in group.rows" :key="row.label" data-topic-row :data-label="row.label" :aria-selected="topics.settings.sel === row.label" :class="topics.settings.sel === row.label ? 'bg-accent' : ''">
          <td>
            <button type="button" class="flex items-center gap-2 py-1 text-start hover:underline" @click="topics.select(row.label)">
              <span :class="['size-2 shrink-0 rounded-full', SWATCH[row.origin]]" aria-hidden="true" />{{ row.label }}
            </button>
          </td>
          <td class="text-end tabular-nums">{{ row.papers }}</td>
          <td>{{ row.origin }}</td>
          <td>{{ row.role }}</td>
          <td class="text-end tabular-nums">{{ row.links }}</td>
        </tr>
      </template>
    </tbody>
  </table>
  <p v-if="!groups.length" role="status" class="text-muted-foreground py-2">No topic matches.</p>
</template>
