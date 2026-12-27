<script setup lang="ts">
import { computed, nextTick, ref } from "vue";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import { focusShown } from "@/corpus/shown";
import { useCitationsStore } from "@/stores/citations";

import { useShownCitation } from "./useShownCitation";
import { MARKS, NAME, textsOf, valueOf } from "./values";

const props = defineProps<{ network: CitationsNetwork }>();
const citations = useCitationsStore();
const { marked, press, escaped, onArrival } = useShownCitation();
const table = ref<HTMLElement | null>(null);
const columns = computed(() => props.network.fields.filter((field) => field.kind !== "text"));
const headers = computed(() => [{ name: NAME, label: "Paper", numeric: false }, ...columns.value.map(({ name, label, kind }) => ({ name, label, numeric: kind === "range" }))]);

function ariaSort(name: string): "ascending" | "descending" | "none" {
  if (props.network.sort !== name) return "none";
  return props.network.desc ? "descending" : "ascending";
}

const rows = computed(() =>
  props.network.papers.map((paper) => ({
    paper,
    cells: columns.value.map((field) => {
      const value = valueOf(paper, field.name);
      return { name: field.name, numeric: field.kind === "range", text: value === undefined ? null : textsOf(field, value).join(", ") };
    }),
  })),
);

// The popup that closed with the arrival gives the focus back to the view in the next tick, which this follows.
onArrival(async () => {
  await nextTick();
  const button = table.value!.querySelector<HTMLElement>('[data-citation-row][aria-selected="true"] button')!;
  button.scrollIntoView({ block: "center" });
  focusShown(button);
});
</script>

<template>
  <div class="relative overflow-x-auto">
    <table ref="table" data-citation-table data-view-focus tabindex="-1" class="w-full text-sm [&_td]:px-2 [&_th]:px-2">
      <caption class="sr-only">Papers in the citation network</caption>
      <thead class="text-muted-foreground text-xs">
        <tr>
          <th v-for="header in headers" :key="header.name" scope="col" :aria-sort="ariaSort(header.name)" :class="['whitespace-nowrap', header.numeric ? 'text-end' : 'text-start']">
            <button type="button" class="hover:text-foreground py-1" :data-sort="header.name" @click="citations.sortBy(header.name, header.numeric)">
              {{ header.label }}<span v-if="network.sort === header.name" aria-hidden="true" class="ms-1">{{ network.desc ? "↓" : "↑" }}</span>
            </button>
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="{ paper, cells } in rows" :key="paper.id" data-citation-row :data-id="paper.id" :aria-selected="citations.settings.sel === paper.id" :class="['border-t', citations.settings.sel === paper.id ? 'bg-accent' : '']" @keydown.esc="paper.id === marked && escaped($event)">
          <td>
            <span class="flex flex-wrap items-center gap-x-2 pb-1 whitespace-nowrap @2xl:flex-nowrap @2xl:pb-0">
              <button type="button" class="flex items-center gap-2 py-1 text-start hover:underline" @click="press(paper.id)">
                <span data-mark :class="['size-2 shrink-0', MARKS[paper.kind]]" aria-hidden="true" />{{ paper.name }}
              </button>
              <span v-if="paper.values.retracted === true" class="border-destructive text-destructive bg-background rounded border px-1 text-xs"><span aria-hidden="true">✕ </span>retracted</span>
              <span v-if="paper.values.matched === false" :class="['text-xs', citations.settings.sel === paper.id ? '' : 'text-muted-foreground']">no OpenAlex match</span>
              <span v-if="paper.kind === 'corpus' && !paper.in_ledger" :class="['text-xs', citations.settings.sel === paper.id ? '' : 'text-muted-foreground']">not a parsed paper in your corpus</span>
            </span>
          </td>
          <td v-for="cell in cells" :key="cell.name" :title="cell.numeric ? undefined : (cell.text ?? undefined)" :class="cell.numeric ? 'text-end tabular-nums' : 'max-w-64 truncate'">
            <template v-if="cell.text !== null">{{ cell.text }}</template>
            <template v-else><span aria-hidden="true">—</span><span class="sr-only">unknown</span></template>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
