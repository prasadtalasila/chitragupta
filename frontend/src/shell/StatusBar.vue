<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import ActionButton from "@/actions/ActionButton.vue";
import { action } from "@/actions/actions";
import { Button } from "@/components/ui/button";
import { SYNC_PATH } from "@/corpus/views";
import JobStatus from "@/jobs/JobStatus.vue";
import { driftedLine } from "@/landing/findings";
import { timeOf } from "@/lib/day";
import { useJobsStore } from "@/stores/jobs";
import { useStatusStore } from "@/stores/status";

// Loaded on first open, to keep it out of the initial JS (the 170 KB budget).
const HealthSheet = defineAsyncComponent(() => import("./HealthSheet.vue"));

const status = useStatusStore();
const jobs = useJobsStore();
const router = useRouter();
const SYNC = action("sync");
const healthLoaded = ref(false);
const healthOpen = ref(false);

const synced = computed(() => {
  if (status.summaryState === "error") return status.summaryProblem;
  if (status.summaryState === "offline") return "The server is not answering";
  if (status.summaryState !== "ready") return "Checking the corpus…";
  if (status.absent) return status.absent;
  const last = status.summary!.last_synced;
  return last === null ? "Never synced" : `Last sync at ${timeOf(last)}`;
});
const syncing = computed(() => jobs.running && jobs.view.job!.verb === "corpus sync");

function openHealth(): void {
  healthLoaded.value = true;
  healthOpen.value = true;
}

onMounted(() => {
  void status.load();
  void jobs.load();
});
</script>

<template>
  <footer aria-label="Corpus health" data-status-bar class="flex min-h-8 shrink-0 items-center gap-3 border-t px-3 text-xs">
    <span v-if="!syncing" data-last-sync class="min-w-0 truncate">{{ synced }}</span>
    <span data-job-slot class="min-w-0"><JobStatus /></span>
    <span v-if="status.driftState === 'ready' && status.drifted" data-drifted>{{ driftedLine(status.drifted) }}</span>
    <span class="flex-1" />
    <Button variant="ghost" size="xs" @click="openHealth">Health</Button>
    <ActionButton :action="SYNC" :busy="jobs.running" @run="router.push(SYNC_PATH)" />
    <HealthSheet v-if="healthLoaded" v-model:open="healthOpen" />
  </footer>
</template>
