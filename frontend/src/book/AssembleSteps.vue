<script setup lang="ts">
import { type Assembly, RULE_WORDS, STEP_MARKS } from "./assemble";

defineProps<{ assembly: Assembly }>();
</script>

<template>
  <ol aria-label="Assembly steps" class="flex flex-col gap-1" data-steps>
    <li v-for="step in assembly.steps" :key="step.id" class="flex flex-col gap-0.5 border-b py-2" :data-step="step.id" :data-state="step.state">
      <p class="flex flex-wrap items-center gap-2">
        <span aria-hidden="true" class="w-4 text-center">{{ STEP_MARKS[step.state].icon }}</span>
        <span class="font-semibold">{{ step.title }}</span>
        <span class="rounded-full border px-2 text-xs">{{ RULE_WORDS[step.rule] }}</span>
        <span class="text-muted-foreground text-xs">{{ STEP_MARKS[step.state].words }}</span>
      </p>
      <p v-if="step.summary" class="ps-6 text-xs">{{ step.summary }}</p>
      <ul v-if="step.lines.length" class="ps-6 text-xs">
        <li v-for="(line, index) in step.lines" :key="index" class="break-words whitespace-pre-wrap">{{ line }}</li>
      </ul>
    </li>
  </ol>
</template>
