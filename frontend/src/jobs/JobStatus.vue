<script setup lang="ts">
import { computed } from "vue";

import { statusLine } from "@/jobs/reduce";
import { useJobsStore } from "@/stores/jobs";
import { useLayoutStore } from "@/stores/layout";

const jobs = useJobsStore();
const layout = useLayoutStore();
const line = computed(() => (jobs.running || !jobs.seen ? statusLine(jobs.view, layout.tier === "narrow") : null));
const progress = computed(() => (jobs.running ? jobs.view.progress : null));
</script>

<!-- One polite region, written only at a job's start and end: never per progress line. -->
<template>
  <span data-job-status class="flex min-w-0 items-center gap-2">
    <button v-if="line" type="button" data-job-line class="truncate underline-offset-4 hover:underline" @click="jobs.openSheet()">{{ line }}</button>
    <progress v-if="progress && progress.total" class="h-1.5 w-16" :max="progress.total" :value="progress.done" aria-label="Job progress" />
    <span role="status" aria-live="polite" class="sr-only">{{ jobs.announcement }}</span>
  </span>
</template>
