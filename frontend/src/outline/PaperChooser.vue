<script setup lang="ts">
import { onBeforeUnmount, ref } from "vue";

import { findRows } from "@/api/explorer";
import type { LedgerRow } from "@/api/generated/corpus/ledger";
import { loadProblem } from "@/api/problems";
import { emptyQuery } from "@/explorer/query";
import { schedule } from "@/search/schedule";
import { OFFLINE, useConsoleStore } from "@/stores/console";

const SHOWN = 20;

const emit = defineEmits<{ choose: [citekey: string] }>();
const log = useConsoleStore();
const text = ref("");
const rows = ref<LedgerRow[]>([]);
const state = ref<"idle" | "loading" | "ready">("idle");
const problem = ref<string | null>(null);

const lane = schedule(
  (q) => findRows({ ...emptyQuery(), q, sort: "match" }),
  (_q, outcome) => {
    state.value = "ready";
    if (outcome.ok) {
      log.payload(outcome.value, false);
      rows.value = outcome.value.view === "items" ? outcome.value.rows.slice(0, SHOWN) : [];
      problem.value = outcome.value.view === "no_ledger" ? outcome.value.message : null;
    } else {
      log.refused("corpus ledger", outcome.error, false);
      rows.value = [];
      problem.value = loadProblem(outcome.error, "list") ?? OFFLINE;
    }
  },
  () => text.value.trim(),
);
onBeforeUnmount(() => lane.cancel());

function typed(value: string): void {
  text.value = value;
  if (!value.trim()) {
    lane.cancel();
    [rows.value, state.value, problem.value] = [[], "idle", null];
    return;
  }
  state.value = "loading";
  lane.type(value.trim());
}
</script>

<template>
  <div role="search" aria-label="Choose a paper" data-paper-chooser class="flex min-h-0 flex-1 flex-col gap-2">
    <input
      type="search"
      aria-label="Find a paper"
      placeholder="Find a paper: citekey, author or title"
      :value="text"
      class="border-input bg-background h-8 w-full rounded-md border px-2 text-sm"
      @input="typed(($event.target as HTMLInputElement).value)"
    >
    <p v-if="state === 'idle'" class="text-muted-foreground text-sm">Find a paper to read its passages beside the outline.</p>
    <p v-else-if="state === 'loading'" role="status" class="text-sm">Searching…</p>
    <p v-else-if="problem" role="alert" class="text-sm">{{ problem }}</p>
    <p v-else-if="!rows.length" role="status" class="text-sm">No paper matches.</p>
    <ul v-else aria-label="Papers found" class="min-h-0 flex-1 overflow-y-auto">
      <li v-for="row in rows" :key="row.citekey">
        <button
          type="button"
          data-choose-paper
          :data-citekey="row.citekey"
          class="group hover:bg-accent focus-visible:ring-ring flex w-full flex-col rounded-sm px-2 py-1 text-start text-sm outline-none focus-visible:ring-2"
          @click="emit('choose', row.citekey)"
        >
          <span class="font-medium">{{ row.title ?? row.citekey }}</span>
          <span class="text-muted-foreground group-hover:text-accent-foreground text-xs">{{ row.citekey }}<template v-if="row.year"> · {{ row.year }}</template></span>
        </button>
      </li>
    </ul>
  </div>
</template>
