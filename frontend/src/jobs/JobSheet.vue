<script setup lang="ts">
import { computed, ref } from "vue";

import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { useJobsStore } from "@/stores/jobs";

import EnrichForm from "./EnrichForm.vue";
import JobProgress from "./JobProgress.vue";
import JobResult from "./JobResult.vue";
import SyncForm from "./SyncForm.vue";

const jobs = useJobsStore();
// Run again shows the forms in place of the ended job it was pressed on; a new job hides them.
const again = ref<string | null>(null);
const shown = computed(() => {
  const job = jobs.view.job;
  if (job === null || (job.state === "ended" && again.value === job.id)) return "idle";
  return job.state === "ended" ? "ended" : "running";
});
</script>

<template>
  <Sheet v-model:open="jobs.open">
    <SheetContent side="right" class="w-full p-4 sm:max-w-lg" data-job-sheet>
      <SheetTitle>Sync and enrich</SheetTitle>
      <SheetDescription>Bring the corpus up to date. The job runs on the server; closing this sheet or the tab does not stop it.</SheetDescription>
      <div class="min-h-0 flex-1 space-y-4 overflow-y-auto pe-2 text-sm">
        <p v-if="jobs.problem" role="alert" data-job-problem>{{ jobs.problem }}</p>
        <p v-else-if="jobs.offline" data-job-offline>Reconnecting. The job keeps running on the server.</p>
        <p v-if="jobs.notice" role="alert" data-job-notice class="whitespace-pre-line">{{ jobs.notice }}</p>
        <template v-if="shown === 'idle'">
          <SyncForm />
          <EnrichForm />
        </template>
        <JobProgress v-else-if="shown === 'running'" />
        <JobResult v-else @again="again = jobs.view.job!.id" />
      </div>
    </SheetContent>
  </Sheet>
</template>
