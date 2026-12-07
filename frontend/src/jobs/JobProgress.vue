<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { useJobsStore } from "@/stores/jobs";

const jobs = useJobsStore();
</script>

<template>
  <section aria-label="Progress" data-job-progress class="space-y-2">
    <p class="text-xs" data-job-started>{{ jobs.view.job?.command ? "Running. The console shows its command." : "Starting…" }}</p>
    <div v-if="jobs.view.progress && jobs.view.progress.total" data-progress class="space-y-1">
      <progress class="w-full" :max="jobs.view.progress.total" :value="jobs.view.progress.done" aria-label="Documents done" />
      <p class="text-xs">{{ jobs.view.progress.done }} of {{ jobs.view.progress.total }}<template v-if="jobs.view.progress.label">: {{ jobs.view.progress.label }}</template></p>
    </div>
    <p v-else-if="jobs.view.parsed" data-parsed class="text-xs">{{ jobs.view.parsed }} parsed so far</p>
    <ul v-if="jobs.view.stages.length" data-stages class="space-y-1">
      <li v-for="stage in jobs.view.stages" :key="stage.name">
        {{ stage.name }}: {{ stage.status }}
        <progress v-if="stage.progress && stage.progress.total" class="w-24" :max="stage.progress.total" :value="stage.progress.done" :aria-label="stage.name" />
      </li>
    </ul>
    <ul v-if="jobs.view.notices.length" data-notices class="max-h-48 overflow-y-auto font-mono text-xs whitespace-pre-wrap">
      <li v-for="(text, index) in jobs.view.notices" :key="index">{{ text }}</li>
    </ul>
    <p v-if="jobs.view.missed" class="text-xs">{{ jobs.view.missed }} earlier lines are no longer held.</p>
    <p v-if="jobs.view.invalid" class="text-xs">{{ jobs.view.invalid }} events could not be shown.</p>
    <p v-if="jobs.view.job?.state === 'cancelling'">Stopping. Papers parsed so far are kept.</p>
    <Button v-if="jobs.running" size="sm" variant="outline" :aria-busy="jobs.view.job?.state === 'cancelling' || jobs.stopping ? 'true' : undefined" @click="jobs.cancel()">Stop</Button>
  </section>
</template>
