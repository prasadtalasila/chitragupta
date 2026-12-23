<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import type { QueryListPayload } from "@/api/generated/draft/query/list";
import { writeProblem } from "@/api/problems";
import { deleteQuery, listQueries } from "@/api/savedQueries";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { dayOf } from "@/lib/day";
import { schedule } from "@/search/schedule";

import { goneFrom } from "./gone";
import { counted } from "./words";

type Row = QueryListPayload["queries"][number];

const emit = defineEmits<{ open: [row: Row]; again: [row: Row] }>();
const filter = ref("");
const list = ref<QueryListPayload | null>(null);
const problem = ref<string | null>(null);
const leaving = ref<{ id: string; name: string } | null>(null);
// Why the row last run again was not.
const gone = ref<{ id: string; why: string } | null>(null);
const none = computed(() => list.value !== null && !list.value.queries.length && !list.value.unreadable.length && !list.value.later.length);

function facts(row: Row): string {
  const mode = row.mode === "keyword" ? "Keywords" : "Semantic";
  return [dayOf(row.saved_at), mode, ...(row.collection ? [row.collection.name] : []), `${counted(row.papers, "paper")}, ${counted(row.passages, "passage")}`, row.summary ? "Summary" : "No summary"].join(" · ");
}

async function again(row: Row): Promise<void> {
  const why = await goneFrom(row.collection);
  if (why === null) emit("again", row);
  else gone.value = { id: row.id, why };
}

async function load(): Promise<void> {
  try {
    list.value = await listQueries(filter.value.trim());
  } catch (error) {
    problem.value = writeProblem(error);
  }
}

const typing = schedule(load, () => undefined, () => filter.value);

function typed(): void {
  problem.value = null;
  typing.type(filter.value);
}

async function remove(): Promise<void> {
  const { id } = leaving.value!;
  leaving.value = null;
  problem.value = null;
  try {
    await deleteQuery(id);
  } catch (error) {
    problem.value = writeProblem(error);
  }
  await load();
}

onMounted(load);
onBeforeUnmount(() => typing.cancel());
</script>

<template>
  <div class="flex flex-col gap-3">
    <input v-model="filter" type="search" aria-label="Filter saved queries" placeholder="Filter saved queries" class="border-input bg-background h-9 w-full max-w-80 rounded-md border px-3 text-sm" @input="typed">
    <p v-if="problem !== null" data-saved-problem role="alert">{{ problem }}</p>
    <p v-if="none" data-saved-none class="text-muted-foreground">{{ filter.trim() ? "No saved query holds that text." : "No saved queries yet. Run one in New, then save it." }}</p>
    <ul v-if="list" class="flex flex-col">
      <li v-for="row in list.queries" :key="row.id" data-saved-row class="flex flex-wrap items-center gap-2 border-b py-3 first:pt-0">
        <div class="me-auto min-w-0">
          <div class="flex flex-wrap items-center gap-2">
            <h3 class="font-semibold break-words">{{ row.query }}</h3>
            <span v-if="row.changed" data-saved-changed class="rounded-sm bg-amber-100 px-1.5 text-xs text-amber-900 dark:bg-amber-950 dark:text-amber-100">Corpus changed since</span>
          </div>
          <p data-saved-facts class="text-muted-foreground text-xs">{{ facts(row) }}</p>
        </div>
        <Button size="sm" variant="outline" :aria-label="`Open: ${row.query}`" @click="emit('open', row)">Open</Button>
        <Button size="sm" variant="outline" :aria-label="`Run again: ${row.query}`" @click="again(row)">Run again</Button>
        <Button size="sm" variant="outline" :aria-label="`Delete: ${row.query}`" @click="leaving = { id: row.id, name: row.query }">Delete</Button>
        <p v-if="gone?.id === row.id" data-saved-gone role="alert" class="basis-full rounded-md bg-amber-100 px-3 py-2 text-amber-900 dark:bg-amber-950 dark:text-amber-100">{{ gone.why }}</p>
      </li>
      <li v-for="id in list.unreadable" :key="id" data-saved-row class="flex flex-wrap items-center gap-2 border-b py-3">
        <div class="me-auto min-w-0">
          <h3 class="font-mono text-xs break-all">{{ id }}</h3>
          <p class="text-muted-foreground text-xs">This file is damaged and can only be deleted.</p>
        </div>
        <Button size="sm" variant="outline" :aria-label="`Delete: ${id}`" @click="leaving = { id, name: id }">Delete</Button>
      </li>
      <li v-for="id in list.later" :key="id" data-saved-row class="border-b py-3">
        <h3 class="font-mono text-xs break-all">{{ id }}</h3>
        {{ " " }}<p class="text-muted-foreground text-xs">A later version of chitragupta saved this. Update chitragupta to read it.</p>
      </li>
    </ul>
    <Dialog :open="leaving !== null" @update:open="leaving = null">
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Delete this saved query?</DialogTitle>
          <DialogDescription>“{{ leaving?.name }}”, with its passages and summary. Nothing keeps a copy.</DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <DialogClose as-child>
            <Button variant="outline">Cancel</Button>
          </DialogClose>
          <Button variant="destructive" @click="remove">Delete</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  </div>
</template>
