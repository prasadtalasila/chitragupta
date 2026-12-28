<script setup lang="ts">
import { ChevronDown, ChevronRight } from "lucide-vue-next";
import { computed, nextTick, ref } from "vue";

import { focusShown } from "@/corpus/shown";
import { type Column, useTopicsStore } from "@/stores/topics";

import { SWATCH } from "./origins";
import { aroundRows, groupRows, matches } from "./rows";
import { useShownTopic } from "./useShownTopic";

const BASE: readonly { column: Column; title: string; numeric?: boolean; hint?: string }[] = [
  { column: "topic", title: "Topic" },
  { column: "papers", title: "Papers", numeric: true },
  { column: "origin", title: "Origin" },
  { column: "role", title: "Role" },
  { column: "links", title: "Links", numeric: true },
];
const DRAFTS: (typeof BASE)[number] = { column: "drafts", title: "Drafts", numeric: true, hint: "Papers in this topic that drafts used, rejected, or left unused" } as const;

const topics = useTopicsStore();
const { marked, press, escaped, onArrival } = useShownTopic();
const table = ref<HTMLElement | null>(null);
// The column shows only once the summary has loaded; a refused summary leaves the table as it was.
const columns = computed(() => (topics.use.value ? [...BASE, DRAFTS] : BASE));
const folded = ref<string[]>([]);
const groups = computed(() => {
  const graph = topics.graph.value!;
  const cut = topics.cut.value?.groups ?? [{ label: "All topics", members: graph.topics.map((topic) => topic.label) }];
  const near = topics.settings.pins.length ? topics.near.value : null;
  const listed = near ? aroundRows(topics.whole.value!, cut, near.topics.map((topic) => topic.label)) : { graph, groups: cut };
  return groupRows(listed.graph, listed.groups, topics.settings.families, topics.settings.q, topics.sort, topics.use.value);
});

// Each topic's steps from the nearest pinned one, as the core counts them; shown only while something is pinned.
const steps = computed(() => (topics.settings.pins.length && topics.near.value ? new Map(topics.near.value.topics.map((topic) => [topic.label, topic.step])) : null));
const span = computed(() => columns.value.length + (steps.value ? 2 : 1));

const stepOf = (label: string) => steps.value!.get(label) || "pinned";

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

onArrival(async () => {
  const label = marked.value!;
  if (!matches(topics.graph.value!.topics.find((topic) => topic.label === label)!, topics.settings.q)) topics.settings.q = "";
  const holder = groups.value.find((group) => group.rows.some((row) => row.label === label));
  // Not among the topics around the pinned ones, so its row is not there to go to.
  if (!holder) return;
  folded.value = folded.value.filter((one) => one !== holder.label);
  await nextTick();
  const button = table.value!.querySelector<HTMLElement>('[data-topic-row][aria-selected="true"] button')!;
  button.scrollIntoView({ block: "center" });
  focusShown(button);
});
</script>

<template>
  <div class="overflow-x-auto">
    <table ref="table" data-topic-table data-view-focus tabindex="-1" class="w-full text-sm [&_td]:px-2 [&_th]:px-2">
      <caption class="sr-only">Topics, grouped by the Groups cut</caption>
      <thead class="text-muted-foreground text-xs">
        <tr>
          <th scope="col" class="w-8 text-start">Pin</th>
          <th v-for="col in columns" :key="col.column" scope="col" :aria-sort="ariaSort(col.column)" :class="col.numeric ? 'text-end' : 'text-start'">
            <button type="button" class="hover:text-foreground py-1" :data-sort="col.column" :title="col.hint" @click="sortBy(col.column)">{{ col.title }}</button>
          </th>
          <th v-if="steps" scope="col" class="text-end">Steps</th>
        </tr>
      </thead>
      <tbody v-for="group in groups" :key="group.label" :data-group="group.label">
        <tr class="bg-muted">
          <th :colspan="span" scope="rowgroup" class="text-start text-xs font-semibold">
            <button type="button" class="flex items-center gap-1 py-1" :aria-expanded="!folded.includes(group.label)" @click="fold(group.label)">
              <ChevronRight v-if="folded.includes(group.label)" class="size-3" aria-hidden="true" />
              <ChevronDown v-else class="size-3" aria-hidden="true" />
              {{ group.label }} · {{ group.rows.length }} topic{{ group.rows.length === 1 ? "" : "s" }}
            </button>
          </th>
        </tr>
        <template v-if="!folded.includes(group.label)">
          <tr v-for="row in group.rows" :key="row.label" data-topic-row :data-label="row.label" :aria-selected="topics.settings.sel === row.label" :class="topics.settings.sel === row.label ? 'bg-accent' : ''" @keydown.esc="row.label === marked && escaped($event)">
            <td>
              <input type="checkbox" :checked="topics.settings.pins.includes(row.label)" :aria-label="`Pin ${row.label}`" class="size-4" @change="topics.togglePin(row.label)">
            </td>
            <td>
              <button type="button" class="flex items-center gap-2 py-1 text-start hover:underline" @click="press(row.label)">
                <span :class="['size-2 shrink-0 rounded-full', SWATCH[row.origin]]" aria-hidden="true" />{{ row.label }}
              </button>
            </td>
            <td class="text-end tabular-nums">{{ row.papers }}</td>
            <td>{{ row.origin }}</td>
            <td>{{ row.role }}</td>
            <td class="text-end tabular-nums">{{ row.links }}</td>
            <td v-if="topics.use.value" class="text-end tabular-nums" data-drafts>{{ row.drafts ? `${row.drafts.used} · ${row.drafts.rejected} · ${row.drafts.unused}` : "—" }}</td>
            <td v-if="steps" class="text-end tabular-nums" data-step>{{ stepOf(row.label) }}</td>
          </tr>
        </template>
      </tbody>
    </table>
  </div>
  <p v-if="!groups.length" role="status" class="text-muted-foreground py-2">No topic matches.</p>
</template>
