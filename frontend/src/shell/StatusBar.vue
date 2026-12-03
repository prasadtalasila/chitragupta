<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, ref } from "vue";

import { Button } from "@/components/ui/button";
import { ageOf } from "@/landing/age";
import { driftedLine } from "@/landing/findings";
import { useStatusStore } from "@/stores/status";

import UnavailableButton from "./UnavailableButton.vue";

// Loaded on first open, to keep it out of the initial JS (the 150 KB budget).
const HealthSheet = defineAsyncComponent(() => import("./HealthSheet.vue"));

const status = useStatusStore();
const healthLoaded = ref(false);
const healthOpen = ref(false);

const synced = computed(() => {
  if (status.summaryState === "error") return status.summaryProblem;
  if (status.summaryState === "offline") return "The server is not answering";
  if (status.summaryState !== "ready") return "Checking the corpus…";
  return status.absent ?? `Last sync ${ageOf(status.summary!.last_synced)}`;
});

function openHealth(): void {
  healthLoaded.value = true;
  healthOpen.value = true;
}

onMounted(() => void status.load());
</script>

<template>
  <footer aria-label="Corpus health" data-status-bar class="flex min-h-8 shrink-0 items-center gap-3 border-t px-3 text-xs">
    <span data-last-sync class="min-w-0 truncate">{{ synced }}</span>
    <span v-if="status.driftState === 'ready' && status.drifted" data-drifted>{{ driftedLine(status.drifted) }}</span>
    <span class="flex-1" />
    <Button variant="ghost" size="xs" @click="openHealth">Health</Button>
    <UnavailableButton size="xs">Sync</UnavailableButton>
    <span data-job-slot />
    <HealthSheet v-if="healthLoaded" v-model:open="healthOpen" />
  </footer>
</template>
