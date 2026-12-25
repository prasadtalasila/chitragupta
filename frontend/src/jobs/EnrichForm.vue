<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";

import { listDrafts } from "@/api/drafts";
import { Button } from "@/components/ui/button";
import { enrichBody, STAGE_WORDS, STAGES, TARGET_WORDS } from "@/jobs/options";
import { useDraftTitlesStore } from "@/stores/draftTitles";
import { useJobsStore } from "@/stores/jobs";

const jobs = useJobsStore();
const titles = useDraftTitlesStore();
const form = reactive({ stages: [] as string[], forDraft: "", target: "host" as "host" | "docker" });
const drafts = ref<string[]>([]);

onMounted(async () => {
  try {
    const listed = (await listDrafts()).dossiers;
    titles.remember(listed);
    drafts.value = listed.flatMap((entry) => (entry.draft === null ? [] : [entry.draft]));
  } catch {
    drafts.value = [];
  }
});
</script>

<template>
  <section aria-labelledby="job-enrich" data-enrich-form class="space-y-2">
    <h3 id="job-enrich" class="font-semibold">Enrich</h3>
    <fieldset class="space-y-1">
      <legend class="text-muted-foreground text-xs">Stages (none checked runs every stage)</legend>
      <label v-for="stage in STAGES" :key="stage" class="flex items-center gap-2"><input v-model="form.stages" type="checkbox" name="stages" :value="stage" />{{ STAGE_WORDS[stage] }}</label>
    </fieldset>
    <label class="flex flex-col gap-1">
      Only the papers this draft cites
      <select v-model="form.forDraft" name="for_draft" class="rounded border px-2 py-1">
        <option value="">Every paper</option>
        <option v-for="draft in drafts" :key="draft" :value="draft">{{ titles.titleOf(draft) }}</option>
      </select>
    </label>
    <label class="flex flex-col gap-1">
      Where it runs
      <select v-model="form.target" name="target" class="rounded border px-2 py-1">
        <option v-for="(words, target) in TARGET_WORDS" :key="target" :value="target">{{ words }}</option>
      </select>
    </label>
    <Button size="sm" :disabled="jobs.starting" @click="jobs.start('enrich', enrichBody(form))">Start enrich</Button>
  </section>
</template>
