<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { useJobsStore } from "@/stores/jobs";

const emit = defineEmits<{ again: [] }>();
const jobs = useJobsStore();
const job = computed(() => jobs.view.job!);
const terminal = computed(() => jobs.view.terminal);

type Result = Extract<NonNullable<typeof jobs.view.terminal>, { kind: "result" }>;

// The payload's own counts and warnings, as the CLI's summary reports them; the page judges none.
function resultLines(found: Result): string[] {
  if (found.verb === "enrich") return [...found.stages.map((stage) => `${stage.name}: ${stage.status}`), ...found.notes];
  const counts = `Parsed ${found.parsed}, skipped ${found.skipped}, failed ${found.failed}, no PDF ${found.no_pdf}, stale ${found.stale_count}.`;
  const warnings = [
    ...(found.timed_out.length ? [`Timed out: ${found.timed_out.join(", ")}`] : []),
    ...(found.low_quality.length ? [`Lost word boundaries: ${found.low_quality.join(", ")}`] : []),
  ];
  return [counts, ...warnings, ...found.notes];
}
</script>

<template>
  <section aria-label="Result" data-job-result class="space-y-2">
    <p class="font-mono text-xs" data-command>{{ job.command }}</p>
    <template v-if="terminal?.kind === 'result'">
      <ul data-result-lines>
        <li v-for="line in resultLines(terminal)" :key="line">{{ line }}</li>
      </ul>
      <div v-if="jobs.view.stale.length" data-stale>
        <h3 class="font-semibold">Stale</h3>
        <ul class="list-disc ps-5">
          <li v-for="found in jobs.view.stale" :key="found.citekey">{{ found.citekey }}: {{ found.detail }}</li>
        </ul>
      </div>
    </template>
    <template v-else-if="terminal?.kind === 'refusal'">
      <p v-if="terminal.refusal.reason === 'writer_busy'">Another sync or enrich is running, perhaps in a terminal.</p>
      <p class="whitespace-pre-line" data-refusal>{{ terminal.refusal.message }}</p>
    </template>
    <p v-else-if="terminal?.kind === 'interrupted'">Stopped. Papers parsed before the stop are kept.</p>
    <p v-else-if="terminal?.kind === 'error'" data-error>{{ terminal.message }}</p>
    <p v-else>The job ended without a result (exit {{ job.exit_code }}).</p>
    <pre v-if="job.stderr_tail" class="max-h-48 overflow-auto text-xs whitespace-pre-wrap" data-stderr>{{ job.stderr_tail }}</pre>
    <div class="flex gap-2">
      <Button size="sm" variant="outline" @click="jobs.open = false">Close</Button>
      <Button size="sm" @click="emit('again')">Run again</Button>
    </div>
  </section>
</template>
