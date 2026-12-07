<script setup lang="ts">
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { useJobsStore } from "@/stores/jobs";

import EnrichForm from "./EnrichForm.vue";
import JobPanel from "./JobPanel.vue";
import SyncForm from "./SyncForm.vue";

const jobs = useJobsStore();
</script>

<template>
  <Sheet v-model:open="jobs.open">
    <SheetContent side="right" class="w-full p-4 sm:max-w-lg" data-job-sheet>
      <SheetTitle>Sync and enrich</SheetTitle>
      <SheetDescription>Bring the corpus up to date. The job runs on the server; closing this sheet or the tab does not stop it.</SheetDescription>
      <JobPanel class="min-h-0 flex-1 overflow-y-auto pe-2">
        <SyncForm />
        <EnrichForm />
      </JobPanel>
    </SheetContent>
  </Sheet>
</template>
