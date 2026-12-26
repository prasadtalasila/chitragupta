<script setup lang="ts">
import { computed, useId } from "vue";

import type { SummaryEvent } from "@/api/generated/webapp/agent-event";
import { Button } from "@/components/ui/button";
import { dayOf } from "@/lib/day";
import type { SavedSummary } from "@/stores/query";

import { counted } from "./words";

const THIN = "Thin evidence";
const MAX_WORDS = 200;

// `summary`: as the agent's stream tells it, or as a saved query holds it. `keys`: the result's citekeys, which link
// to their papers. `said`: the id of an element that already says `cannotAsk`.
const props = defineProps<{ summary: SummaryEvent | SavedSummary; keys: readonly string[]; saved: boolean; waiting: boolean; cannotAsk: string | null; said?: string }>();
const emit = defineEmits<{ stop: []; again: []; hide: []; paper: [citekey: string] }>();

const why = useId();
const state = computed(() => ("state" in props.summary ? props.summary.state : "done"));
// One of the agent's stream was written just now; a saved one on its day.
const line = computed(() => {
  const from = "written" in props.summary ? `on ${dayOf(props.summary.written)}` : `from ${counted(props.summary.given.length, "passage")}`;
  return `Written by the agent ${from} · ${props.saved ? "saved with this query" : "check it against them"}`;
});
const check = computed(() => props.summary.check);
const thin = computed(() => props.summary.text.startsWith(THIN));

// Text and nothing else: a citekey of the result becomes a button, and markup stays the characters it is.
const parts = computed(() => {
  const text = thin.value ? props.summary.text.slice(THIN.length) : props.summary.text;
  const known = new Set(props.keys);
  return text.split(/(@[\w:.#$%&+?<>~/-]*\w)/).map((part) => ({ text: part, citekey: part.startsWith("@") && known.has(part.slice(1)) ? part.slice(1) : null }));
});
</script>

<template>
  <section data-query-summary aria-label="Summary" class="bg-muted/30 flex flex-col gap-2 rounded-md border p-3">
    <div class="flex flex-wrap items-center gap-2">
      <h3 class="font-semibold">Summary</h3>
      <p v-if="state === 'done'" class="text-muted-foreground text-xs">{{ line }}</p>
      <div class="ms-auto flex gap-2">
        <Button v-if="state === 'writing'" size="sm" variant="outline" @click="emit('stop')">Stop</Button>
        <template v-else>
          <Button size="sm" variant="outline" class="disabled:pointer-events-auto" :disabled="Boolean(cannotAsk)" :title="cannotAsk ?? undefined" :aria-describedby="cannotAsk ? (said ?? why) : undefined" @click="emit('again')">Summarise again</Button>
          <Button size="sm" variant="outline" @click="emit('hide')">Hide</Button>
        </template>
      </div>
      <p v-if="state !== 'writing' && cannotAsk && !said" :id="why" class="text-muted-foreground w-full text-end text-xs">{{ cannotAsk }}</p>
    </div>
    <div role="status" class="flex flex-col gap-2">
      <p v-if="state === 'writing'" class="text-muted-foreground">{{ waiting ? "The agent is waiting for your answer in the Agent pane." : "The agent is writing…" }}</p>
      <p v-else-if="state === 'failed'">No summary: {{ (summary as SummaryEvent).why }}</p>
      <p v-else data-summary-text class="max-w-prose break-words whitespace-pre-wrap"><span v-if="thin" data-summary-thin class="rounded-sm bg-amber-100 px-1 font-semibold text-amber-900 dark:bg-amber-900 dark:text-amber-100">{{ THIN }}</span><template v-for="(part, index) in parts" :key="index"><button v-if="part.citekey" type="button" class="text-primary inline min-h-0! min-w-0! underline underline-offset-2" @click="emit('paper', part.citekey)">{{ part.text }}</button><template v-else>{{ part.text }}</template></template></p>
      <template v-if="check">
        <p v-if="check.unknown.length" data-summary-unknown class="text-destructive text-xs">Cites papers it was not given: {{ check.unknown.join(", ") }}.</p>
        <p v-if="check.too_long" data-summary-long class="text-xs">Longer than {{ MAX_WORDS }} words ({{ check.words }}).</p>
      </template>
    </div>
  </section>
</template>
