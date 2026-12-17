<script setup lang="ts">
import AgendaList from "@/steps/AgendaList.vue";
import { Button } from "@/components/ui/button";
import { useStepsStore } from "@/stores/steps";

import type { BookResult } from "./useChapters";

defineProps<{ result: BookResult }>();
const steps = useStepsStore();
</script>

<template>
  <section aria-label="Results" role="status" data-book-result class="flex flex-col gap-2 rounded-md border p-3 text-sm">
    <h4 class="font-semibold">{{ result.title }}</h4>
    <p v-if="result.problem" role="alert" class="text-destructive">{{ result.problem }}</p>
    <p v-for="(line, index) in result.lines" :key="index" class="break-words whitespace-pre-wrap">{{ line }}</p>
    <section v-for="block in result.agenda" :key="block.draft" :aria-label="`Agenda: ${block.title}`" class="flex flex-col gap-1">
      <h5 class="font-semibold">{{ block.title }}</h5>
      <AgendaList :agenda="steps.drafts[block.draft]?.entry?.agenda ?? null" :draft="block.draft" @accepted="steps.refresh(block.draft)" />
    </section>
    <div v-if="result.actions?.length" class="flex flex-wrap gap-2">
      <Button v-for="item in result.actions" :key="item.label" size="sm" variant="outline" class="min-h-11" @click="item.run()">{{ item.label }}</Button>
    </div>
  </section>
</template>
