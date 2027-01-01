<script setup lang="ts">
import { computed, inject, ref, watch } from "vue";

import { addWord, getSuggestions } from "@/api/draftText";
import { writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { useConsoleStore } from "@/stores/console";

import { STYLE, type StyleRow } from "./context";

const props = defineProps<{ row: StyleRow; asked?: boolean }>();
const style = inject(STYLE)!;
const card = computed(() => props.row.finding);
const words = ref<string[] | null>(null);
const busy = ref(false);
const problem = ref<string | null>(null);

const choiceOf = (word: string) => ({ label: word, text: word, lead: "", trail: "", replacement: word });
const choices = computed(() => (words.value ?? []).map(choiceOf));
const fitting = computed(() => style.fitting({ ...card.value, choices: choices.value }));

const wanted = ref(false);

// Only for a card the person opened: cards open by themselves are many, and the server's queue is short.
async function suggest(): Promise<void> {
  wanted.value = true;
  try {
    words.value = (await getSuggestions(card.value.match, style.draft)).suggestions;
  } catch (error) {
    problem.value = `Suggestions could not be read: ${writeProblem(error)}`;
  }
}

watch(() => props.asked, (asked) => asked && !wanted.value && void suggest(), { immediate: true });

async function add(): Promise<void> {
  busy.value = true;
  problem.value = null;
  try {
    useConsoleStore().payload(await addWord(card.value.match), false);
    void style.recheck();
  } catch (error) {
    useConsoleStore().refused("draft style add-word", error, false);
    problem.value = writeProblem(error);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <Button v-if="!wanted" size="xs" variant="outline" @click="suggest">Suggest corrections</Button>
  <Button v-for="choice in choices" :key="choice.label" size="xs" :disabled="!fitting.some((one) => one.label === choice.label)" @click="style.fix(card, choice)">
    {{ choice.label }}
  </Button>
  <span v-if="words && !words.length" class="text-muted-foreground self-center">No suggestion.</span>
  <Button size="xs" variant="outline" :disabled="busy" @click="add">Add to dictionary</Button>
  <span v-if="problem" role="alert" class="text-destructive basis-full">{{ problem }}</span>
</template>
