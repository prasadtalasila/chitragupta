<script setup lang="ts">
import { onMounted, ref } from "vue";

import { listDrafts } from "@/api/drafts";
import { useDraftTitlesStore } from "@/stores/draftTitles";

const draft = defineModel<string | null>({ required: true });
const titles = useDraftTitlesStore();
const drafts = ref<string[]>([]);
const problem = ref(false);

onMounted(async () => {
  try {
    const listed = (await listDrafts()).dossiers;
    titles.remember(listed);
    drafts.value = listed.flatMap((entry) => (entry.draft && !entry.draft_missing ? [entry.draft] : []));
    if (draft.value && !drafts.value.includes(draft.value)) draft.value = null;
  } catch {
    problem.value = true;
  }
});
</script>

<template>
  <label class="flex min-w-0 items-center gap-1 text-xs">
    <span class="shrink-0">Pick into</span>
    <select
      data-draft-chooser
      :value="draft ?? ''"
      class="border-input bg-background h-8 min-w-0 max-w-56 rounded-md border px-2 text-sm"
      @change="draft = ($event.target as HTMLSelectElement).value || null"
    >
      <option value="">Choose a draft</option>
      <option v-for="found in drafts" :key="found" :value="found">{{ titles.titleOf(found) }}</option>
    </select>
    <span v-if="problem" role="alert" class="text-destructive">The drafts could not be listed.</span>
  </label>
</template>
