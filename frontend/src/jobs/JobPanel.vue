<script setup lang="ts">
import { onBeforeUnmount, onMounted } from "vue";

import { useJobsStore } from "@/stores/jobs";

import EnrichForm from "./EnrichForm.vue";
import JobProgress from "./JobProgress.vue";
import JobResult from "./JobResult.vue";
import SyncForm from "./SyncForm.vue";

const jobs = useJobsStore();
onMounted(() => jobs.show(true));
onBeforeUnmount(() => jobs.show(false));
</script>

<template>
  <div class="@container space-y-4 text-sm" data-job-panel>
    <p class="text-muted-foreground">Bring the corpus up to date. The job runs on the server; closing this tab does not stop it.</p>
    <p v-if="jobs.problem" role="alert" data-job-problem>{{ jobs.problem }}</p>
    <p v-else-if="jobs.offline" data-job-offline>Reconnecting. The job keeps running on the server.</p>
    <p v-if="jobs.notice" role="alert" data-job-notice class="whitespace-pre-line">{{ jobs.notice }}</p>
    <JobProgress v-if="jobs.running" class="bg-muted/40 rounded-md border p-3" />
    <JobResult v-else-if="jobs.view.job" class="bg-muted/40 rounded-md border p-3" />
    <!-- One fieldset: a running job turns every option off at once, and none of them moves. -->
    <fieldset :disabled="jobs.running" data-job-options class="grid min-w-0 grid-cols-1 gap-6 disabled:opacity-60 @2xl:grid-cols-2">
      <SyncForm />
      <EnrichForm />
    </fieldset>
  </div>
</template>
