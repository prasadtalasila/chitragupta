<script setup lang="ts">
import { computed } from "vue";

import { SYNC_PATH } from "@/corpus/views";
import { statusLine } from "@/jobs/reduce";
import { useJobsStore } from "@/stores/jobs";
import { useLayoutStore } from "@/stores/layout";

const jobs = useJobsStore();
const layout = useLayoutStore();
// A sync that went well says so by its time, beside this.
const synced = computed(() => jobs.view.job?.verb === "corpus sync" && [null, "result"].includes(jobs.view.job.outcome));
const line = computed(() => (jobs.running || (!jobs.seen && !synced.value) ? statusLine(jobs.view, layout.tier === "narrow") : null));
const progress = computed(() => (jobs.running ? jobs.view.progress : null));
</script>

<!-- One polite region, written only at a job's start and end: never per progress line. -->
<template>
  <span data-job-status class="flex min-w-0 items-center gap-2">
    <RouterLink v-if="line" :to="SYNC_PATH" data-job-line class="truncate underline-offset-4 hover:underline">{{ line }}</RouterLink>
    <progress v-if="progress && progress.total" class="h-1.5 w-16" :max="progress.total" :value="progress.done" aria-label="Job progress" />
    <span role="status" aria-live="polite" class="sr-only">{{ jobs.announcement }}</span>
  </span>
</template>
