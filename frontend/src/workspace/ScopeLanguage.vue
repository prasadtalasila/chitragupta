<script setup lang="ts">
import { ref } from "vue";

import { writeProblem } from "@/api/problems";
import { changedOnDisk, confirmThen } from "@/authored/confirm";
import { SAVE_FIRST } from "@/carry/labels";
import { Button } from "@/components/ui/button";

const SUGGESTED = ["en-GB", "en-US", "en-IN"];

const props = defineProps<{ draft: string; language: string | null; dirty: boolean }>();
const emit = defineEmits<{ moved: [] }>();
const problem = ref<string | null>(null);

async function change(): Promise<void> {
  problem.value = null;
  const field = { name: "language", label: "Language", required: true, start: props.language ?? undefined, suggest: SUGGESTED };
  try {
    if (await confirmThen("/api/draft/dossier/set-language", { draft: props.draft }, { action: "Set the language", field, open: false })) emit("moved");
  } catch (error) {
    problem.value = writeProblem(error);
    if (changedOnDisk(error)) emit("moved");
  }
}
</script>

<template>
  <div data-scope-language class="mt-1 flex flex-wrap items-center gap-2 text-sm">
    <p data-language role="status">Language: <strong class="font-semibold">{{ language ?? "Not set" }}</strong></p>
    <Button size="sm" variant="outline" data-change-language aria-label="Change language…" :disabled="dirty" :aria-describedby="dirty ? 'language-waits' : undefined" @click="change">Change…</Button>
    <span v-if="dirty" id="language-waits" class="text-muted-foreground text-xs">{{ SAVE_FIRST }}</span>
    <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
  </div>
</template>
