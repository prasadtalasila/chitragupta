<script setup lang="ts">
import { computed, nextTick, ref, useId } from "vue";

import { Button } from "@/components/ui/button";

import { addTerm, type CardTerm, type List, LIST_HEADINGS, removeTerm, termsOf, whereIs } from "./cardText";

const props = defineProps<{ text: string; list: List; hint: string; readonly: boolean }>();
const emit = defineEmits<{ change: [text: string] }>();
const id = useId();
const root = ref<HTMLElement | null>(null);
const typed = ref("");
const said = ref("");
const heading = computed(() => LIST_HEADINGS[props.list]);
const terms = computed(() => termsOf(props.text, props.list));

// The terms as they stand in the file, each run of one group under its name.
const runs = computed(() => {
  const found: { group: string | null; terms: { index: number; term: CardTerm["term"] }[] }[] = [];
  terms.value.forEach(({ term, group }, index) => {
    if (!found.length || found.at(-1)!.group !== group) found.push({ group, terms: [] });
    found.at(-1)!.terms.push({ index, term });
  });
  return found;
});

const withoutMark = (line: string): string => line.trim().replace(/^[-*]\s+/, "");

// Adds what no list holds yet, and says of the rest where it is.
function addAll(found: readonly string[]): void {
  let { text } = props;
  const held: string[] = [];
  for (const term of found) {
    const where = whereIs(text, term);
    if (where === props.list) held.push(`${term} is already here.`);
    else if (where) held.push(`${term} is already under ${LIST_HEADINGS[where]}. Remove it there first.`);
    else text = addTerm(text, props.list, term);
  }
  said.value = held.join(" ");
  // One term that was refused stays, to be mended.
  if (found.length > 1 || !held.length) typed.value = "";
  if (text !== props.text) emit("change", text);
}

// Also on leaving the box, so that a term typed just before Save is saved.
function add(): void {
  const term = withoutMark(typed.value);
  if (term) addAll([term]);
}

// A list pasted from elsewhere: one term a line, which the box would run together.
function paste(event: ClipboardEvent): void {
  const lines = event.clipboardData!.getData("text").split(/\r\n|\r|\n/);
  if (lines.length === 1) return;
  event.preventDefault();
  addAll([typed.value, ...lines].map(withoutMark).filter(Boolean));
}

async function remove(term: string, index: number): Promise<void> {
  emit("change", removeTerm(props.text, props.list, term));
  // The button pressed is gone: the focus goes to the one now in its place, or to the box.
  await nextTick();
  const left = root.value!.querySelectorAll<HTMLElement>("[data-remove-term]");
  (left[index] ?? root.value!.querySelector<HTMLElement>("input")!).focus();
}
</script>

<template>
  <section ref="root" :data-terms="list" :aria-labelledby="`${id}-name`" class="flex flex-col gap-2 border-t pt-3">
    <h2 :id="`${id}-name`" class="font-semibold">{{ heading }} <span class="text-muted-foreground font-normal">· {{ hint }}</span></h2>
    <div v-for="(run, at) in runs" :key="at" class="flex flex-col gap-1">
      <p v-if="run.group" class="text-muted-foreground text-xs">{{ run.group }}</p>
      <ul :aria-label="run.group ?? heading" class="flex flex-wrap gap-1.5">
        <li v-for="{ term, index } in run.terms" :key="index" data-term class="inline-flex max-w-full items-center rounded-full border ps-3" :class="readonly && 'pe-3'">
          <span class="min-w-0 py-0.5 break-words">{{ term }}</span>
          <button v-if="!readonly" type="button" data-remove-term :aria-label="`Remove ${term} from ${heading}`" class="text-muted-foreground hover:text-foreground min-h-7 min-w-7 shrink-0 rounded-full pointer-coarse:min-h-11 pointer-coarse:min-w-11" @click="remove(term, index)">×</button>
        </li>
      </ul>
    </div>
    <p v-if="readonly && !terms.length" class="text-muted-foreground">No terms.</p>
    <form v-if="!readonly" class="flex flex-wrap items-center gap-2" @submit.prevent="add">
      <input v-model="typed" :name="`add-${list}`" autocomplete="off" placeholder="Add a term" :aria-label="`Add a term to ${heading}`" :aria-describedby="said ? `${id}-said` : undefined" class="border-input bg-background w-48 rounded-full border border-dashed px-3 py-0.5 pointer-coarse:min-h-11" @input="said = ''" @change="add" @paste="paste" />
      <Button v-if="typed.trim()" type="submit" size="sm" variant="outline" :aria-label="`Add to ${heading}`">Add</Button>
      <span v-if="said" :id="`${id}-said`" role="alert" class="text-destructive text-xs">{{ said }}</span>
    </form>
  </section>
</template>
