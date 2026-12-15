<script setup lang="ts">
import { computed } from "vue";

import type { Answer } from "@/api/carry";
import type { Choice } from "@/api/generated/draft/carry";

import { ANSWERS, answerOf, QUESTIONS, WORDS } from "./labels";

const props = defineProps<{ choices: readonly Choice[]; busy: boolean }>();
const emit = defineEmits<{ answer: [name: Answer, answer: string] }>();

// One answer per flag, as the CLI takes it: every item the flag covers is listed under its question.
const asked = computed(() => {
  const found = new Map<Answer, { subjects: string[]; taken: string }>();
  for (const choice of props.choices) {
    const name = answerOf(choice.flag);
    const held = found.get(name) ?? { subjects: [], taken: choice.taken };
    held.subjects.push(choice.subject);
    found.set(name, held);
  }
  return [...found].map(([name, held]) => ({ name, ...held }));
});
</script>

<template>
  <div class="flex flex-col gap-3 text-sm">
    <fieldset v-for="(question, index) in asked" :key="question.name" data-choice :data-flag="question.name" class="flex flex-col gap-1.5 rounded-md border p-3">
      <legend class="px-1 font-semibold">{{ index + 1 }} · {{ QUESTIONS[question.name] }}: {{ question.subjects.join(", ") }}</legend>
      <label v-for="answer in ANSWERS[question.name]" :key="answer" class="flex items-start gap-2">
        <input type="radio" class="mt-1" :name="`carry-${question.name}`" :value="answer" :checked="question.taken === answer" :disabled="busy" @change="emit('answer', question.name, answer)" />
        <span>{{ WORDS[answer] }}<span v-if="answer === ANSWERS[question.name][0]" class="text-muted-foreground"> (default)</span></span>
      </label>
    </fieldset>
    <p class="text-muted-foreground rounded-md border border-dashed p-3 text-xs">
      Every choice starts on its safe default. Cited figures, tables and equations outside the selection are brought along, and a paper the target rejected is reopened; both are shown on the review step, not asked here.
    </p>
  </div>
</template>
