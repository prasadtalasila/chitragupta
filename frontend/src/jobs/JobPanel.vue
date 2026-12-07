<script setup lang="ts">
import { computed, ref } from "vue";

import { useJobsStore } from "@/stores/jobs";

import JobProgress from "./JobProgress.vue";
import JobResult from "./JobResult.vue";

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
  <div class="space-y-4 text-sm">
    <p v-if="jobs.problem" role="alert" data-job-problem>{{ jobs.problem }}</p>
    <p v-else-if="jobs.offline" data-job-offline>Reconnecting. The job keeps running on the server.</p>
    <p v-if="jobs.notice" role="alert" data-job-notice class="whitespace-pre-line">{{ jobs.notice }}</p>
    <slot v-if="shown === 'idle'" />
    <JobProgress v-else-if="shown === 'running'" />
    <JobResult v-else @again="again = jobs.view.job!.id" />
  </div>
</template>
