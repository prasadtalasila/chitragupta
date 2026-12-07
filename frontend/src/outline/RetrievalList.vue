<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from "vue";

import { noticeOf } from "@/agent/problems";
import type { RetrieveSearchPayload, SearchHit } from "@/api/generated/draft/retrieve/search";
import { retrieveEvidence, retrieveSearch } from "@/api/outline";
import { getPaper } from "@/api/paper";
import { loadProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { logged, OFFLINE } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

import PickButton from "./PickButton.vue";
import type { Outline } from "./useOutline";

const PaperReader = defineAsyncComponent(() => import("@/paper/PaperReader.vue"));

const props = defineProps<{ outline: Outline }>();
const shell = useShellStore();
const query = ref("");
const answer = ref<RetrieveSearchPayload | null>(null);
const busy = ref(false);
const problem = ref<string | null>(null);
const evidence = ref<Record<string, string[]>>({});
// A document hit names its paper and no passage: the paper opens here, and its passages are picked.
const reading = ref<string | null>(null);

const section = computed(() => props.outline.section.value);
const queries = computed(() => props.outline.payload.value?.sections.find((found) => found.heading === section.value)?.queries ?? []);
const hits = computed(() => [...(answer.value?.results ?? [])].sort((a, b) => b.score - a.score));
const keyOf = (hit: SearchHit) => `${hit.citekey}#${hit.passage_index ?? hit.page ?? hit.text.length}`;

watch(queries, (found) => (query.value = found[0] ?? ""), { immediate: true });

async function search(): Promise<void> {
  const q = query.value.trim();
  if (!q || busy.value) return;
  busy.value = true;
  problem.value = null;
  try {
    answer.value = await logged("draft retrieve search", retrieveSearch(q));
    evidence.value = {};
    reading.value = null;
  } catch (error) {
    problem.value = loadProblem(error, "list") ?? OFFLINE;
  } finally {
    busy.value = false;
  }
}

async function showEvidence(hit: SearchHit): Promise<void> {
  try {
    const found = await logged("draft retrieve evidence", retrieveEvidence(answer.value!.query, hit.citekey));
    evidence.value = { ...evidence.value, [keyOf(hit)]: found.passages };
  } catch (error) {
    problem.value = loadProblem(error, "list") ?? OFFLINE;
  }
}

// The pick names the paper's own passage, by the digest of the text the paper route gives for it.
async function pick(hit: SearchHit): Promise<void> {
  try {
    const paper = await getPaper(hit.citekey);
    await props.outline.pick(hit.citekey, hit.passage_index!, paper.passages[hit.passage_index!]?.text ?? "");
  } catch (error) {
    shell.toast = { text: noticeOf(error) };
  }
}
</script>

<template>
  <PaperReader v-if="reading" :citekey="reading">
    <template #start>
      <Button variant="outline" size="sm" data-back-to-hits @click="reading = null">◂ Passages</Button>
    </template>
  </PaperReader>
  <section v-else aria-labelledby="retrieval-title" data-retrieval class="flex min-h-0 flex-1 flex-col gap-2" :aria-busy="busy || undefined">
    <h3 id="retrieval-title" class="text-sm font-semibold">
      {{ section ? `Retrieved for ${section}` : "Retrieval" }}<template v-if="answer"> · {{ hits.length }} passages</template>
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
    <p v-if="!section" class="text-muted-foreground text-xs">Choose a section in the outline to search its queries.</p>
    <p v-if="problem" role="alert" class="text-sm">{{ problem }}</p>
    <p v-if="answer && !hits.length" role="status" class="text-sm">No passage matches.</p>
    <ol v-if="hits.length" aria-label="Passages, best first" class="min-h-0 flex-1 overflow-y-auto">
      <li v-for="hit in hits" :key="keyOf(hit)" data-hit :data-citekey="hit.citekey" class="border-b px-1 py-2 text-sm">
        <p class="text-muted-foreground mb-1 text-xs">
          {{ hit.page === null ? "" : `Page ${hit.page} · ` }}{{ hit.citekey }}<template v-if="hit.title"> · {{ hit.title }}</template>
        </p>
        <p class="whitespace-pre-wrap">{{ hit.text }}</p>
        <div class="mt-1 flex flex-wrap gap-2">
          <PickButton v-if="hit.passage_index !== null" :outline="outline" @pick="pick(hit)" />
          <Button v-else variant="outline" size="sm" data-read-hit @click="reading = hit.citekey">Read to pick</Button>
          <Button variant="outline" size="sm" data-evidence @click="showEvidence(hit)">Evidence</Button>
          <span v-if="shell.picked[`${hit.citekey}#${hit.passage_index}`]" data-picked class="text-xs">{{ shell.picked[`${hit.citekey}#${hit.passage_index}`] }}</span>
        </div>
        <ul v-if="evidence[keyOf(hit)]" :aria-label="`Evidence from ${hit.citekey}`" data-evidence-list class="mt-1 list-disc ps-5 text-xs">
          <li v-for="(found, at) in evidence[keyOf(hit)]" :key="at">{{ found }}</li>
        </ul>
      </li>
    </ol>
  </section>
</template>
