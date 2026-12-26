<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, ref, watch } from "vue";

import { noticeOf } from "@/agent/problems";
import type { RetrieveSearchPayload, SearchHit } from "@/api/generated/draft/retrieve/search";
import { retrieveEvidence, searchPassages } from "@/api/outline";
import { getPaper } from "@/api/paper";
import { loadProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { plural } from "@/paper/labels";
import { queryOf } from "@/query/url";
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { logged, OFFLINE } from "@/stores/console";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";
import { useShellStore } from "@/stores/shell";

import DiscardOutline from "./DiscardOutline.vue";
import PickButton from "./PickButton.vue";
import { type Outline, UNSAVED } from "./useOutline";

const PaperReader = defineAsyncComponent(() => import("@/paper/PaperReader.vue"));

const NO_PARAGRAPH = "This hit names no paragraph: read the paper to pick there";
const ELSEWHERE = "The reader shows another parse of this paper: read the paper to pick there.";

const props = defineProps<{ outline: Outline }>();
const shell = useShellStore();
const ledger = useLedgerTitlesStore();
const query = ref("");
const answer = ref<RetrieveSearchPayload | null>(null);
const busy = ref(false);
const problem = ref<string | null>(null);
const evidence = ref<Record<string, string[]>>({});
const reading = ref<string | null>(null);
// The reader's index each picked hit was filed by, where the reader numbers the paper's passages its own way.
const filed = ref<Record<string, number>>({});
const asking = ref(false);
const refused = ref<string | null>(null);

const section = computed(() => props.outline.section.value);
const queries = computed(() => props.outline.payload.value?.sections.find((found) => found.heading === section.value)?.queries ?? []);
const shared = computed(() => (props.outline.why.value ? `Pick is unavailable: ${props.outline.why.value.replace(/^./, (first) => first.toLowerCase())}.` : null));
const typed = computed(() => queryOf(query.value));
const recorded = computed(() => queries.value.map(queryOf).includes(typed.value));
const hits = computed(() => [...(answer.value?.results ?? [])].sort((a, b) => b.score - a.score));
const keyOf = (hit: SearchHit) => `${hit.citekey}#${hit.passage_index ?? hit.page ?? hit.text.length}`;
const titleOf = (hit: SearchHit) => ledger.titles[hit.citekey] ?? hit.title ?? hit.citekey;
const pickedOf = (hit: SearchHit) => shell.picked[`${hit.citekey}#${filed.value[keyOf(hit)] ?? hit.passage_index}`];

onMounted(() => void ledger.load());
// On a new section only: a pick or an added query reloads the outline, and the box keeps what was typed, as it does
// when the outline first arrives after the person has started typing.
watch(section, (_, before) => {
  if (!before && query.value.trim()) return;
  query.value = queries.value[0] ?? "";
}, { immediate: true });
watch(asking, () => (refused.value = null));

async function search(): Promise<void> {
  const q = query.value.trim();
  if (!q || busy.value) return;
  busy.value = true;
  problem.value = null;
  try {
    answer.value = await logged("draft retrieve search", searchPassages(q), { open: false });
    evidence.value = {};
    filed.value = {};
    reading.value = null;
  } catch (error) {
    problem.value = loadProblem(error, "list") ?? OFFLINE;
  } finally {
    busy.value = false;
  }
}

async function showEvidence(hit: SearchHit): Promise<void> {
  try {
    const found = await logged("draft retrieve evidence", retrieveEvidence(answer.value!.query, hit.citekey), { open: false });
    evidence.value = { ...evidence.value, [keyOf(hit)]: found.passages };
  } catch (error) {
    problem.value = loadProblem(error, "list") ?? OFFLINE;
  }
}

// The pick route checks the digest against the reader's passage at that index, which is the search's own unless an
// enriched parse numbers the paper's passages another way.
async function pick(hit: SearchHit): Promise<void> {
  try {
    const shown = (await getPaper(hit.citekey)).passages;
    const at = shown[hit.passage_index!]?.text === hit.text ? hit.passage_index! : shown.findIndex((found) => found.text === hit.text);
    if (at < 0) {
      shell.toast = { text: ELSEWHERE };
      return;
    }
    filed.value = { ...filed.value, [keyOf(hit)]: at };
    await props.outline.pick(hit.citekey, at, hit.text);
  } catch (error) {
    shell.toast = { text: noticeOf(error) };
  }
}

async function addQuery(): Promise<void> {
  const said = await props.outline.addQuery(typed.value);
  asking.value = said !== null;
  refused.value = said;
}
</script>

<template>
  <PaperReader v-if="reading" :citekey="reading">
    <template #start>
      <Button variant="outline" size="sm" data-back-to-hits @click="reading = null">◂ Paragraphs</Button>
    </template>
  </PaperReader>
  <section v-else aria-labelledby="retrieval-title" data-retrieval class="flex min-h-0 flex-1 flex-col gap-2" :aria-busy="busy || undefined">
    <h3 id="retrieval-title" class="text-sm font-semibold">
      {{ section ? `Retrieved for ${section}` : "Retrieval" }}<template v-if="answer"> · {{ plural(hits.length, "paragraph") }}</template>
    </h3>
    <form class="flex flex-wrap items-center gap-2" data-retrieval-form @submit.prevent="search">
      <label for="retrieval-query" class="text-xs">Query</label>
      <input
        id="retrieval-query"
        v-model="query"
        type="search"
        list="retrieval-queries"
        placeholder="Choose the section's query or type another"
        class="border-input bg-background h-8 min-w-40 flex-1 rounded-md border px-2 text-sm"
      >
      <datalist id="retrieval-queries">
        <option v-for="found in queries" :key="found" :value="found" />
      </datalist>
      <Button type="submit" size="sm" :disabled="busy || !query.trim()">Search</Button>
    </form>
    <div v-if="section && typed && !recorded" class="flex flex-wrap gap-2">
      <UnavailableButton v-if="outline.dirty.value" :why="UNSAVED" data-add-query>Add to {{ section }}'s queries</UnavailableButton>
      <Button v-else variant="outline" size="sm" data-add-query :disabled="outline.busy.value" @click="asking = true">Add to {{ section }}'s queries</Button>
    </div>
    <DiscardOutline :outline="outline" />
    <p v-if="!section && !hits.length" class="text-muted-foreground text-xs">Choose a section in the outline to search its queries.</p>
    <p v-if="problem" role="alert" class="text-sm">{{ problem }}</p>
    <p v-if="answer && !hits.length" role="status" class="text-sm">No paragraph matches.</p>
    <p v-if="hits.length && shared" id="retrieval-pick-blocked" data-pick-blocked class="text-muted-foreground text-xs">{{ shared }}</p>
    <ol v-if="hits.length" aria-label="Paragraphs, best first" class="min-h-0 flex-1 overflow-y-auto">
      <li v-for="hit in hits" :key="keyOf(hit)" data-hit :data-citekey="hit.citekey" class="border-b px-1 py-2 text-sm">
        <p class="text-muted-foreground mb-1 text-xs">
          <span :title="hit.citekey" data-hit-paper>{{ titleOf(hit) }}</span>{{ hit.page === null ? "" : ` · Page ${hit.page}` }}
        </p>
        <p class="whitespace-pre-wrap">{{ hit.text }}</p>
        <div class="mt-1 flex flex-wrap gap-2">
          <PickButton :outline="outline" said="retrieval-pick-blocked" :blocked="hit.passage_index === null ? NO_PARAGRAPH : null" @pick="pick(hit)" />
          <Button variant="outline" size="sm" data-read-hit @click="reading = hit.citekey">Read the paper</Button>
          <Button variant="outline" size="sm" data-evidence @click="showEvidence(hit)">Evidence</Button>
          <span v-if="pickedOf(hit)" data-picked class="text-xs">{{ pickedOf(hit) }}</span>
        </div>
        <ul v-if="evidence[keyOf(hit)]" :aria-label="`Evidence from ${hit.citekey}`" data-evidence-list class="mt-1 list-disc ps-5 text-xs">
          <li v-for="(found, at) in evidence[keyOf(hit)]" :key="at">{{ found }}</li>
        </ul>
      </li>
    </ol>
    <Dialog v-model:open="asking">
      <DialogContent data-confirm-query>
        <DialogHeader>
          <DialogTitle>Add to {{ section }}'s queries</DialogTitle>
          <DialogDescription>Add '{{ typed }}' to {{ section }}'s queries in outline.md?</DialogDescription>
        </DialogHeader>
        <p v-if="refused" role="alert" class="text-destructive text-sm">{{ refused }}</p>
        <DialogFooter>
          <DialogClose as-child>
            <Button variant="outline" data-confirm-cancel>Cancel</Button>
          </DialogClose>
          <Button data-confirm-add :disabled="outline.busy.value" @click="addQuery">Add</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  </section>
</template>
