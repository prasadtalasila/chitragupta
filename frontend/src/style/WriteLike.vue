<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, ref, watch } from "vue";
import { RouterLink } from "vue-router";

import type { DossierStylePayload } from "@/api/generated/draft/dossier/style";
import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { getLearntStyle } from "@/api/learntStyle";
import { writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { draftUrl, keyOf } from "@/lib/draftUrls";
import { plural } from "@/paper/labels";
import { useAgentStore } from "@/stores/agent";
import { useConfirmStore } from "@/stores/confirm";
import { useLandingStore } from "@/stores/landing";

import AskToRead from "./AskToRead.vue";
import { nameOf, NEEDED, rangeOf, short } from "./features";
import PaperName from "./PaperName.vue";
import PaperNotes from "./PaperNotes.vue";
import { type Pick, picksOf } from "./picks";
import { useStyles } from "./styles";

const ChoosePapers = defineAsyncComponent(() => import("./ChoosePapers.vue"));

const GOES = "Wait for the measurement to finish.";
const TABLE = "w-full [&_td]:px-3 [&_td]:py-2 [&_td]:align-top [&_th]:px-3 [&_th]:py-1.5 [&_th]:text-start";

const props = defineProps<{ draft: string; stage?: StepsEntry["stage"]; onChanged?: () => void }>();
const agent = useAgentStore();
const asking = useConfirmStore();
const landing = useLandingStore();
const store = useStyles();
const mine = store.of(props.draft);
// Undefined until it is read; null: no papers were chosen yet.
const found = ref<DossierStylePayload | null>();
const problem = ref("");
const choosing = ref(false);
// Loaded on first open, and then kept.
const opened = ref(false);
const start = ref<Pick[]>([]);
let asked = 0;

const measuring = computed(() => mine.measuring && asking.pending === null);
const reading = computed(() => found.value === undefined && problem.value === "");
// The id of the line that says why papers cannot be chosen now: the present choice is not known before style.md is read.
const why = computed(() => (measuring.value ? "measuring-why" : reading.value ? "style-reading" : undefined));
const needed = computed(() => !found.value!.observed.length || Object.values(found.value!.note_states).some((state) => state !== "fresh"));
const file = computed(() => {
  const key = keyOf(props.draft, landing.dossiers);
  return key && draftUrl(key, "dossier", "style.md");
});

async function reload(): Promise<void> {
  const own = ++asked;
  try {
    const answer = await getLearntStyle(props.draft);
    if (own !== asked) return;
    found.value = answer;
    problem.value = "";
  } catch (error) {
    if (own !== asked) return;
    found.value = undefined;
    problem.value = writeProblem(error);
  }
}
onMounted(reload);
watch(() => mine.measured, reload);
// It writes the notes and the patterns during its turn, which ends with no gate that would say so.
watch(() => agent.running, (runs) => !runs && void reload());
defineExpose({ reload });

function open(from: Pick[]): void {
  start.value = from;
  opened.value = true;
  choosing.value = true;
}

function choose(): void {
  if (!mine.measuring && !reading.value) open(mine.unsent ?? picksOf(found.value?.chosen ?? null));
}

async function measure(picks: Pick[]): Promise<void> {
  const ended = await store.measure(props.draft, picks);
  if (ended === "cancelled") {
    mine.unsent = null;
    return open(picks);
  }
  if (ended === "done") props.onChanged?.();
}
</script>

<template>
  <div data-write-like class="flex flex-col gap-4" :aria-busy="measuring || undefined">
    <div class="flex flex-wrap items-center gap-x-3 gap-y-2">
      <p v-if="found" data-style-source class="me-auto min-w-0 break-words">
        <template v-if="found.chosen.papers === null">{{ found.source }}</template>
        <template v-else>
          <span v-for="(each, at) in found.chosen.collections" :key="each.name">{{ at ? ", " : "" }}<strong class="font-semibold">{{ each.name }}</strong><span class="text-muted-foreground">{{ " collection" }}</span></span>
          <template v-if="found.chosen.papers.length">{{ found.chosen.collections.length ? ", " : "" }}<strong class="font-semibold">{{ plural(found.chosen.papers.length, "single paper") }}</strong></template>
          <span class="text-muted-foreground">{{ ` · ${plural(found.papers.length, "paper")}` }}<template v-if="found.chosen.collections.length + found.chosen.papers.length > 1">{{ " in all" }}</template></span>
        </template>
      </p>
      <p v-else-if="found === null" data-no-papers class="me-auto">No papers are chosen yet. Choose some whose writing this draft should follow.</p>
      <p v-else-if="reading" id="style-reading" role="status" class="me-auto">Reading style.md…</p>
      <span v-if="measuring" id="measuring-why" class="text-muted-foreground ms-auto text-xs">{{ GOES }}</span>
      <Button data-choose-papers size="sm" :variant="found === null ? 'default' : 'outline'" class="aria-disabled:opacity-50" :class="!found && found !== null && 'ms-auto'" :aria-disabled="why !== undefined || undefined" :aria-describedby="why" @click="choose">Choose papers…</Button>
    </div>
    <p v-if="measuring" data-measuring role="status">Measuring the papers. You can leave this page.</p>
    <p v-if="mine.measureProblem" role="alert" class="text-destructive whitespace-pre-line">{{ mine.measureProblem }}</p>
    <div v-if="mine.measureNotes.length" data-measure-notes><p v-for="line in mine.measureNotes" :key="line">{{ line }}</p></div>
    <div v-if="problem" class="flex flex-col items-start gap-1">
      <p role="alert" class="text-destructive">{{ problem }}</p>
      <RouterLink v-if="file" :to="file" class="inline-flex w-fit items-center underline underline-offset-2">Open style.md</RouterLink>
    </div>
    <template v-if="found">
      <div v-if="Object.keys(found.copied).length" data-copied role="group" aria-label="Copied wording" class="flex flex-col gap-1 rounded-md border border-amber-400 bg-amber-50 p-3 text-amber-950 dark:bg-amber-950 dark:text-amber-50">
        <p><strong>style.md holds wording copied from a paper.</strong> Say it in your own words.</p>
        <template v-for="(runs, citekey) in found.copied" :key="citekey"><p v-for="run in runs" :key="run">“{{ run }}” <span class="text-xs break-all">{{ citekey }}</span></p></template>
        <RouterLink v-if="file" :to="file" class="inline-flex w-fit items-center underline underline-offset-2">Open style.md</RouterLink>
      </div>
      <section aria-labelledby="style-measured" class="flex flex-col gap-2">
        <h2 id="style-measured" class="text-base font-semibold">Measured by the code</h2>
        <div class="overflow-x-auto rounded-md border">
          <table data-measured :class="TABLE">
            <thead class="bg-muted border-b text-xs"><tr><th scope="col" class="w-1/2">Feature</th><th scope="col">Range in these papers</th></tr></thead>
            <tbody>
              <tr v-for="row in found.rows" :key="row.feature" class="border-b last:border-b-0">
                <th scope="row" class="py-2! font-normal">{{ nameOf(row.feature) }}</th>
                <td :class="row.low === '-' && 'text-muted-foreground'">{{ rangeOf(row, found.papers.length) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="short(found.rows)" data-range-needs class="text-muted-foreground text-xs">A range needs at least {{ NEEDED }} papers that give a value.</p>
      </section>
      <section aria-labelledby="style-observed" class="flex flex-col gap-2">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 id="style-observed" class="text-base font-semibold">Seen by the agent</h2>
          <AskToRead :draft="draft" :stage="stage" :needed="needed" :waits="measuring ? GOES : null" />
        </div>
        <p v-if="!found.observed.length" data-observed-none class="text-muted-foreground">No patterns yet: the agent writes them after it has read the papers.</p>
        <div v-else class="overflow-x-auto rounded-md border">
          <table data-observed :class="TABLE">
            <thead class="bg-muted border-b text-xs"><tr><th scope="col">Pattern</th><th scope="col" class="w-2/5">Seen in</th></tr></thead>
            <tbody>
              <tr v-for="(each, at) in found.observed" :key="at" class="border-b last:border-b-0">
                <td class="whitespace-pre-line">{{ each.pattern }}</td>
                <td>
                  <details v-if="each.seen_in.length">
                    <summary class="w-fit cursor-pointer">{{ plural(each.seen_in.length, "paper") }}</summary>
                    <ul class="mt-1 flex flex-col gap-1"><li v-for="key in each.seen_in" :key="key"><PaperName :citekey="key" /></li></ul>
                  </details>
                  <span v-else class="text-muted-foreground">not named</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <PaperNotes :states="found.note_states" />
      </section>
      <section data-clashes aria-labelledby="style-clashes" class="flex flex-col gap-2">
        <h2 id="style-clashes" class="text-base font-semibold">Where they clash with your standards</h2>
        <ul v-if="found.conflicts.length" class="flex flex-col gap-2">
          <li v-for="(each, at) in found.conflicts" :key="at">{{ nameOf(each.what) }}: the standard wins. <span class="text-muted-foreground">{{ each.standard }}</span></li>
        </ul>
        <p v-else-if="!found.unreadable.length" class="text-muted-foreground">Nothing clashes.</p>
        <div v-if="found.unreadable.length" data-unreadable class="border-destructive/50 flex flex-col gap-1 rounded-md border p-3">
          <p v-for="line in found.unreadable" :key="line" class="text-destructive break-words whitespace-pre-wrap">{{ line }}</p>
          <p>This part of the list is not shown. Put each field on one line, as “name: words”, in style.md.</p>
          <RouterLink v-if="file" :to="file" class="inline-flex w-fit items-center underline underline-offset-2">Open style.md</RouterLink>
        </div>
      </section>
    </template>
    <ChoosePapers v-if="opened" v-model:open="choosing" :start="start" :unknown="found?.chosen.papers === null" @measure="measure" />
  </div>
</template>
