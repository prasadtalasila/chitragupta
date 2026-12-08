<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { step } from "@/lib/roving";
import { useExplorerStore } from "@/stores/explorer";

import { REST } from "./lines";
import { readerQuery } from "./query";

const explorer = useExplorerStore();
const route = useRoute();
const router = useRouter();
const open = computed(() => String(route.params.citekey));
const openIndex = computed(() => explorer.rows.findIndex((row) => row.citekey === open.value));
const active = ref(-1);
let timer: ReturnType<typeof setTimeout> | undefined;

watch(openIndex, (index) => (active.value = index), { immediate: true });
onBeforeUnmount(() => clearTimeout(timer));

// By replace, so a walk through the list leaves one history entry and Back leaves R1 in one step.
function openAt(index: number): void {
  clearTimeout(timer);
  const citekey = explorer.rows[index]!.citekey;
  void router.replace({ name: "paper", params: { citekey }, query: readerQuery({ ...explorer.query, sel: citekey }, route.query) });
}

// A move selects at once and opens after the rest, so a walk through ten rows loads one paper.
function move(index: number): void {
  active.value = index;
  clearTimeout(timer);
  timer = setTimeout(() => openAt(index), REST);
  document.getElementById(optionId(index))?.scrollIntoView({ block: "nearest" });
}

function optionId(index: number): string {
  return `reader-row-${index}`;
}

function onKey(event: KeyboardEvent): void {
  if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
  if (event.key === "Enter" && active.value >= 0) {
    event.preventDefault();
    openAt(active.value);
    return;
  }
  const next = step(event.key, active.value, explorer.rows.length);
  if (next === null) return;
  event.preventDefault();
  move(next);
}
</script>

<template>
  <ul
    role="listbox"
    aria-label="Results"
    tabindex="0"
    data-reader-list
    :aria-activedescendant="active >= 0 ? optionId(active) : undefined"
    class="flex flex-col focus:outline-none"
    @keydown="onKey"
  >
    <li
      v-for="(row, index) in explorer.rows"
      :id="optionId(index)"
      :key="row.citekey"
      role="option"
      :data-citekey="row.citekey"
      :aria-selected="index === active"
      :aria-current="index === openIndex || undefined"
      class="aria-selected:bg-accent cursor-default rounded-sm px-2 py-1.5 text-sm"
      @click="openAt(index)"
    >
      <span class="block truncate font-medium">{{ row.title ?? row.citekey }}</span>
      <span class="block truncate font-mono text-xs">{{ row.citekey }}</span>
    </li>
  </ul>
</template>
