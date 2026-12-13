<script setup lang="ts">
import { onMounted, ref } from "vue";

import { writeProblem } from "@/api/problems";
import type { LedgerRow } from "@/api/generated/corpus/ledger";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useLandingStore } from "@/stores/landing";

import type { StyleMode } from "./newDraft";
import { type CollectionRow, findPapers, listCollections } from "./papers";
import { useForm } from "./useForm";

const form = useForm();
const landing = useLandingStore();

const collections = ref<CollectionRow[] | null>(null);
const found = ref<LedgerRow[]>([]);
const query = ref("");
const problem = ref("");
let asked = 0;

const MODES: readonly { id: StyleMode; label: string }[] = [
  { id: "collection", label: "Collection" },
  { id: "papers", label: "Papers" },
  { id: "draft", label: "Same as a draft" },
];

onMounted(async () => {
  try {
    collections.value = await listCollections();
  } catch (error) {
    collections.value = [];
    problem.value = writeProblem(error);
  }
  await landing.ensure();
});

async function search(): Promise<void> {
  const text = query.value.trim();
  const mine = ++asked;
  if (!text) {
    found.value = [];
    return;
  }
  try {
    const rows = await findPapers(text);
    if (mine === asked) found.value = rows;
  } catch (error) {
    problem.value = writeProblem(error);
  }
}

function toggle(row: LedgerRow): void {
  const picked = form.stylePapers;
  form.stylePapers = picked.includes(row.citekey) ? picked.filter((key) => key !== row.citekey) : [...picked, row.citekey];
}

function unparsed(row: CollectionRow): number {
  return row.papers - row.parsed;
}

function styled() {
  return landing.dossiers.filter((entry) => entry.style !== null && entry.draft !== null);
}
</script>

<template>
  <div data-style-picker class="flex flex-col gap-2 ps-6">
    <Tabs activation-mode="manual" :model-value="form.styleMode" @update:model-value="form.styleMode = $event as StyleMode">
      <TabsList aria-label="Where the example papers come from">
        <TabsTrigger v-for="mode in MODES" :key="mode.id" :value="mode.id">{{ mode.label }}</TabsTrigger>
      </TabsList>
    </Tabs>
    <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
    <fieldset v-if="form.styleMode === 'collection'" class="flex flex-col gap-1 text-sm">
      <legend class="sr-only">Collection</legend>
      <p v-if="collections === null" role="status">Loading collections.</p>
      <p v-else-if="!collections.length" class="text-muted-foreground">No collections recorded.</p>
      <label v-for="row in collections" :key="row.slug" class="flex items-center gap-2">
        <input v-model="form.styleCollection" type="radio" name="style-collection" :value="row.slug">
        <span class="flex-1">{{ row.display }}</span>
        <span class="text-muted-foreground text-xs">{{ row.papers }} papers · {{ row.parsed }} parsed</span>
      </label>
      <template v-for="row in collections" :key="row.slug">
        <p v-if="form.styleCollection === row.slug && unparsed(row) > 0" class="text-xs" data-unparsed>
          {{ unparsed(row) }} papers in this collection are not parsed yet. Sync first, or pick papers instead.
        </p>
      </template>
      <p class="text-muted-foreground text-xs">Measures every paper in the collection into style.md. One collection at a time.</p>
    </fieldset>
    <fieldset v-else-if="form.styleMode === 'papers'" class="flex flex-col gap-1 text-sm">
      <legend class="sr-only">Papers</legend>
      <input v-model="query" type="search" aria-label="Search the ledger" placeholder="Search the ledger: battery degradation" class="border-input bg-background h-9 rounded-md border px-2" @input="search">
      <label v-for="row in found" :key="row.citekey" class="flex items-center gap-2" :class="{ 'text-muted-foreground': row.status !== 'parsed' }">
        <input type="checkbox" :checked="form.stylePapers.includes(row.citekey)" :disabled="row.status !== 'parsed'" @change="toggle(row)">
        <span>{{ row.citekey }} · {{ row.title ?? "No title" }}, {{ row.year }}</span>
        <span v-if="row.status !== 'parsed'" class="text-xs">not parsed, can't be picked</span>
      </label>
      <p v-if="form.stylePapers.length" class="text-xs">Picked: {{ form.stylePapers.join(", ") }}</p>
      <p class="text-muted-foreground text-xs">Citekeys only come from the search results. There is no box to type one in.</p>
    </fieldset>
    <fieldset v-else class="flex flex-col gap-1 text-sm">
      <legend class="sr-only">Same as a draft</legend>
      <p v-if="!styled().length" class="text-muted-foreground">No draft has a learnt style yet.</p>
      <label v-for="entry in styled()" :key="entry.name" class="flex items-center gap-2">
        <input v-model="form.styleDraft" type="radio" name="style-draft" :value="entry.draft">
        <span class="flex-1 font-mono text-xs">{{ entry.draft }}</span>
        <span class="text-muted-foreground text-xs">{{ entry.style }}</span>
      </label>
      <p class="text-muted-foreground text-xs">Lists drafts whose dossier has a style.md. Re-measures the same papers that draft's scope.md names, so the style is current, not a stale copy.</p>
    </fieldset>
  </div>
</template>
