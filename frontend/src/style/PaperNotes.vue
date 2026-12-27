<script setup lang="ts">
import { computed, ref } from "vue";

import { getStyleNote } from "@/api/learntStyle";
import { writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";

import PaperName from "./PaperName.vue";

const WORDS: Readonly<Record<string, string>> = { fresh: "up to date", stale: "out of date", missing: "missing" };

// `states`: the core's word for each paper's note, by its citekey.
const props = defineProps<{ states: Readonly<Record<string, string>> }>();
const open = ref<string | null>(null);
const note = ref<{ of: string; text: string } | null>(null);
const problem = ref<{ of: string; text: string } | null>(null);

const counts = computed(() => Object.entries(WORDS).map(([state, words]) => `${Object.values(props.states).filter((each) => each === state).length} ${words}`).join(" · "));

async function read(citekey: string): Promise<void> {
  problem.value = null;
  note.value = null;
  open.value = open.value === citekey ? null : citekey;
  if (open.value === null) return;
  try {
    const found = await getStyleNote(citekey);
    // Another was asked for meanwhile.
    if (open.value !== citekey) return;
    note.value = { of: citekey, text: found.note! };
  } catch (error) {
    if (open.value !== citekey) return;
    problem.value = { of: citekey, text: writeProblem(error) };
    open.value = null;
  }
}
</script>

<template>
  <details data-notes>
    <summary class="text-muted-foreground w-fit cursor-pointer">Notes: {{ counts }}</summary>
    <ul aria-label="Notes on the papers" class="mt-2 divide-y rounded-md border">
      <li v-for="(state, citekey) in states" :key="citekey" :data-note="citekey" class="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2">
        <PaperName :citekey="String(citekey)" class="min-w-0 flex-1 basis-56" />
        <span data-note-state class="text-xs">{{ WORDS[state] }}</span>
        <Button v-if="state !== 'missing'" size="sm" variant="outline" :aria-expanded="open === citekey" @click="read(String(citekey))">{{ open === citekey ? "Hide the note" : "Read the note" }}</Button>
        <p v-if="note && note.of === citekey && open === citekey" data-note-text class="basis-full whitespace-pre-line">{{ note.text }}</p>
        <p v-if="problem?.of === citekey" role="alert" class="text-destructive basis-full">{{ problem.text }}</p>
      </li>
    </ul>
  </details>
</template>
