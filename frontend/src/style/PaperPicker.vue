<script setup lang="ts">
import { computed, nextTick, ref, useId, watch } from "vue";

import type { CollectionEntry, LedgerRow } from "@/api/generated/corpus/ledger";
import { plural } from "@/paper/labels";

import { NEEDED } from "./features";
import { idOf, type Pick, pickOf } from "./picks";
import { parsed, useLibrary, waiting } from "./useLibrary";

const SHOWN = 20;
const ROW = "group hover:bg-accent flex min-h-10 w-full items-center justify-between gap-3 px-2 py-1.5 text-start disabled:pointer-events-none disabled:text-muted-foreground max-sm:min-h-11";

const picks = defineModel<Pick[]>({ required: true });
// `unknown`: the choice it opens with leaves out single papers style.md does not name.
defineProps<{ unknown?: boolean }>();
defineSlots<{ actions?(props: { blocked: string | null }): unknown }>();

const { collections, papers, matches, problem, unsearched, search, count, nameOf, entryOf, counted, blocked } = useLibrary(() => picks.value);
const root = ref<HTMLElement | null>(null);
const box = ref<HTMLInputElement | null>(null);
const query = ref("");
const said = ref("");
const [collectionsId, papersId] = [useId(), useId()];

const wanted = computed(() => query.value.trim().toLowerCase());
const chosen = computed(() => new Set(picks.value.map(idOf)));
const offeredCollections = computed(() => collections.value!.filter((each) => !chosen.value.has(`collection:${each.slug}`) && `${each.display}\n${each.slug}`.toLowerCase().includes(wanted.value)));
const offeredPapers = computed(() => (matches.value ?? papers.value).filter((row) => !chosen.value.has(`paper:${row.citekey}`)));
const shownPapers = computed(() => offeredPapers.value.slice(0, SHOWN));
const none = computed(() => (papers.value.length || collections.value?.length ? "Nothing else matches." : "The corpus has no papers yet."));
const different = computed(() => (counted.value.different === 1 ? "1 paper" : `${counted.value.different} different papers`));

watch(picks, (now) => now.forEach((pick) => pick.kind === "collection" && pick.slug !== null && void count(pick.slug)), { immediate: true });

function collectionNote(entry: CollectionEntry): string {
  const held = plural(entry.papers, "paper");
  return waiting(entry) ? `${held}, ${waiting(entry)} not parsed yet` : held;
}

// The button pressed goes, and the focus with it: the one in its place takes it, or the search box.
async function put(next: Pick[], from: string, at: number): Promise<void> {
  picks.value = next;
  await nextTick();
  const left = root.value!.querySelectorAll<HTMLElement>(`${from}:not(:disabled)`);
  (left[Math.min(at, left.length - 1)] ?? box.value!).focus();
}

function add(pick: Pick, event: Event): void {
  const list = (event.currentTarget as HTMLElement).closest("ul")!.dataset.list!;
  const from = `[data-list="${list}"] [data-pick]`;
  const at = [...root.value!.querySelectorAll(`${from}:not(:disabled)`)].indexOf(event.currentTarget as Element);
  said.value = `${nameOf(pick)} added`;
  void put([...picks.value, pick], from, at);
}

function remove(at: number): void {
  said.value = `${nameOf(picks.value[at]!)} removed`;
  void put(picks.value.filter((_, index) => index !== at), "[data-chip-remove]", at);
}

const paperOf = (row: LedgerRow): Pick => ({ kind: "paper", citekey: row.citekey });

defineExpose({ focus: () => box.value!.focus() });
</script>

<template>
  <div ref="root" data-paper-picker class="flex min-h-0 min-w-0 flex-col gap-3 text-sm">
    <p v-if="unknown" data-picker-unknown>style.md does not say which single papers were chosen, so add them again.</p>
    <ul v-if="picks.length" aria-label="Chosen" class="flex max-h-32 shrink-0 flex-wrap gap-2 overflow-y-auto p-0.5">
      <li v-for="(pick, at) in picks" :key="idOf(pick)" data-chip class="flex max-w-full items-center rounded-full border ps-3 max-sm:min-h-11" :class="pick.kind === 'collection' && 'bg-kept/50'">
        <span class="min-w-0 truncate" :title="nameOf(pick)">{{ nameOf(pick) }}</span><span v-if="pick.kind === 'collection' && entryOf(pick.slug)" class="shrink-0 whitespace-pre">{{ ` · ${plural(entryOf(pick.slug)!.papers, "paper")}` }}</span>
        <button type="button" data-chip-remove :aria-label="`Remove ${nameOf(pick)}`" class="hover:bg-muted ms-1 size-8 shrink-0 rounded-full max-sm:size-11" @click="remove(at)"><span aria-hidden="true">✕</span></button>
      </li>
    </ul>
    <input ref="box" v-model="query" type="search" aria-label="Find a collection or a paper" placeholder="Find a collection or a paper" class="border-input bg-background h-10 w-full shrink-0 rounded-md border px-3 max-sm:h-11" @input="search(query.trim())" @keydown.enter.prevent>
    <p v-if="problem || unsearched" role="alert" class="text-destructive">{{ problem || unsearched }}</p>
    <p v-else-if="!collections" role="status">Reading the corpus…</p>
    <div v-if="collections" class="flex max-h-[40dvh] min-h-0 flex-col gap-3 overflow-y-auto">
      <section v-if="offeredCollections.length" :aria-labelledby="collectionsId">
        <h3 :id="collectionsId" class="text-muted-foreground pb-1 text-xs font-semibold">Collections</h3>
        <ul data-list="collections" class="divide-y border-t">
          <li v-for="entry in offeredCollections" :key="entry.slug">
            <button type="button" :data-pick="`collection:${entry.slug}`" :class="ROW" :disabled="!entry.papers || waiting(entry) > 0" @click="add(pickOf(entry, collections), $event)">
              <span class="min-w-0">{{ entry.display }}</span> <span class="text-muted-foreground group-hover:text-accent-foreground shrink-0 text-xs">{{ collectionNote(entry) }}</span>
            </button>
          </li>
        </ul>
      </section>
      <section v-if="shownPapers.length" :aria-labelledby="papersId">
        <h3 :id="papersId" class="text-muted-foreground pb-1 text-xs font-semibold">Papers</h3>
        <ul data-list="papers" class="divide-y border-t">
          <li v-for="row in shownPapers" :key="row.citekey">
            <button type="button" :data-pick="`paper:${row.citekey}`" :class="ROW" :disabled="!parsed(row)" @click="add(paperOf(row), $event)">
              <span class="min-w-0">{{ row.title ?? "No title" }}</span>{{ " " }}
              <span class="text-muted-foreground group-hover:text-accent-foreground max-w-1/2 shrink-0 text-end text-xs wrap-anywhere">{{ row.citekey }}<span v-if="!parsed(row)" class="block">{{ " not parsed yet" }}</span></span>
            </button>
          </li>
        </ul>
        <p v-if="offeredPapers.length > SHOWN" data-more-papers class="text-muted-foreground border-t px-2 pt-2 text-xs">{{ SHOWN }} of {{ offeredPapers.length }} papers shown. Search to find the others.</p>
      </section>
      <p v-if="!offeredCollections.length && !shownPapers.length" data-picker-none class="text-muted-foreground">{{ none }}</p>
    </div>
    <div class="flex flex-wrap items-center justify-end gap-2">
      <p role="status" data-count class="me-auto min-w-0 flex-1 basis-60">
        <span v-if="!picks.length">Nothing chosen.</span>
        <span v-else-if="counted.counting">Counting the papers…</span>
        <span v-else-if="counted.uncounted">The papers could not be counted.</span>
        <strong v-else class="font-semibold">{{ different }}</strong>
        <span class="text-muted-foreground">
          <template v-if="counted.twice && !counted.counting && !counted.uncounted">{{ counted.twice === 1 ? " One is" : ` ${counted.twice} are` }} in more than one of your choices.</template>
          Ranges need at least {{ NEEDED }}.</span>
      </p>
      <slot name="actions" :blocked="blocked" />
    </div>
    <p role="status" data-picker-said class="sr-only">{{ said }}</p>
  </div>
</template>
