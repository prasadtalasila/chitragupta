<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";

import { listDrafts } from "@/api/drafts";
import { Button } from "@/components/ui/button";
import { enrichBody, enrichCommand, STAGES } from "@/jobs/options";
import { useDraftTitlesStore } from "@/stores/draftTitles";
import { useJobsStore } from "@/stores/jobs";

const jobs = useJobsStore();
const titles = useDraftTitlesStore();
const form = reactive({ stages: [] as string[], forDraft: "", target: "host" as "host" | "docker" });
const drafts = ref<string[]>([]);
const command = computed(() => enrichCommand(form));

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
      <label v-for="stage in STAGES" :key="stage" class="flex items-center gap-2"><input v-model="form.stages" type="checkbox" name="stages" :value="stage" />{{ stage }}</label>
    </fieldset>
    <label class="flex flex-col gap-1">
      Only the papers this draft cites
      <select v-model="form.forDraft" name="for_draft" class="rounded border px-2 py-1">
        <option value="">Every paper</option>
        <option v-for="draft in drafts" :key="draft" :value="draft">{{ titles.titleOf(draft) }}</option>
      </select>
    </label>
    <label class="flex flex-col gap-1">
      Target
      <select v-model="form.target" name="target" class="rounded border px-2 py-1">
        <option value="host">host</option>
        <option value="docker">docker</option>
      </select>
    </label>
    <p class="text-muted-foreground font-mono text-xs" data-command>{{ command }}</p>
    <Button size="sm" :disabled="jobs.starting" @click="jobs.start('enrich', enrichBody(form))">Start</Button>
  </section>
</template>
