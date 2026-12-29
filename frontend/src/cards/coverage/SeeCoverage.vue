<script setup lang="ts">
import { computed, defineAsyncComponent, inject, ref } from "vue";

import { Button } from "@/components/ui/button";

import { COVERAGE, where } from "./context";

// Loaded on the first See source, like the Source cards' overlay, so the draft workspace's own chunk stays small.
const PaperOverlay = defineAsyncComponent(() => import("@/paper/PaperOverlay.vue"));
const coverage = inject(COVERAGE)!;
const seeing = computed(() => (coverage.seeing?.by === coverage.view ? coverage.seeing : null));
const reason = ref("");
const reasoning = ref(false);
const best = computed(() => {
  const { card, row } = seeing.value!;
  const mine = new Set(card.queries.map((one) => one.query));
  return row.queries.filter((hit) => mine.has(hit.query)).sort((one, other) => one.rank - other.rank)[0] ?? row.queries[0]!;
});
// The row the core writes: its cells cleaned as `citation_coverage._reject._cell` cleans them, its query the one that ranked
// the paper best of all, and the marker dated today.
const cell = (text: string) => text.split(/\s+/).filter(Boolean).join(" ").replaceAll("|", "\\|").replaceAll("<!--", "<!-");
const written = computed(() => [...seeing.value!.row.queries].sort((one, other) => one.rank - other.rank)[0]!.query);
const today = () => new Date().toISOString().slice(0, 10);
const preview = computed(() => `| \`${seeing.value!.row.citekey}\` | ${cell(written.value)} | ${cell(reason.value) || "rejected from coverage card, no reason given"} <!-- coverage-card ${today()} --> |`);

function close(): void {
  coverage.seeing = null;
  reason.value = "";
  reasoning.value = false;
}

async function reject(): Promise<void> {
  const { card, row } = seeing.value!;
  const typed = reason.value.trim() || null;
  close();
  await coverage.reject(card, row, typed);
}
</script>

<template>
  <PaperOverlay
    v-if="seeing"
    :key="`${seeing.card.id}:${seeing.row.citekey}`"
    :citekey="seeing.row.citekey"
    :passage="seeing.row.passage"
    :description="`Found for § ${where(seeing.card)} by “${best.query}”, rank ${best.rank} · not cited in this draft`"
    :marker="`p. ${seeing.row.passage?.page} · matched passage`"
    @close="close"
  >
    <template #footer>
      <div v-if="seeing.reasoning || reasoning" data-reason class="flex flex-col gap-1.5 rounded-md border p-2 text-sm">
        <label class="font-semibold">
          Reject {{ seeing.row.citekey }} for this draft · reason <span class="text-muted-foreground font-normal">(optional)</span>
          <textarea v-model="reason" rows="2" class="mt-1 block w-full rounded border p-1 font-normal" placeholder="Why it is left out" />
        </label>
        <p class="text-muted-foreground text-xs">Writes to rejected.md: <code>{{ preview }}</code></p>
        <div class="flex justify-end gap-1.5">
          <Button size="sm" variant="outline" @click="seeing.reasoning ? close() : (reasoning = false)">Cancel</Button>
          <Button size="sm" :disabled="coverage.busy || (seeing.reasoning && !reason.trim())" @click="reject">Reject</Button>
        </div>
      </div>
      <div v-else class="flex justify-end">
        <Button size="sm" variant="outline" @click="reasoning = true">Reject…</Button>
      </div>
    </template>
  </PaperOverlay>
</template>
