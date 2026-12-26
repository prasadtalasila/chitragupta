<script setup lang="ts">
import { computed, ref } from "vue";

import type { CheckFinding, CheckResult } from "@/api/generated/review/results";
import { writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { ageOf } from "@/landing/age";
import { timeOf } from "@/lib/day";
import RunsView from "@/runs/RunsView.vue";
import { CHECK_RUNS, type Run } from "@/workspace/catalogue";

import DownloadMenu from "./DownloadMenu.vue";
import FindingsTable from "./FindingsTable.vue";
import type { Check } from "./questions";
import type { CheckRuns } from "./runs";

const props = defineProps<{ draft: string; check: Check; result: CheckResult; findings: readonly CheckFinding[] | null; runs: CheckRuns; alone: boolean }>();
const emit = defineEmits<{ run: []; wrote: []; back: [] }>();
const more = ref(false);
const undownloaded = ref("");

const mine = computed(() => props.runs.running === props.check.aid);
const problem = computed(() => props.runs.problems[props.check.aid] || undownloaded.value);
const fixed = computed(() => ({ draft: props.draft }));
const baseline = computed((): Record<string, string> => (props.result.files.json ? { baseline: props.result.files.json } : {}));
const labels = computed(() => ({ [props.check.run]: "Run with options…", [props.check.run.replace("POST", "GET").replace(/\/write$/, "") as Run]: "Print to the console" }));

function press(): void {
  if (mine.value) return;
  undownloaded.value = "";
  emit("run");
}
</script>

<template>
  <section :data-check-detail="check.aid" :aria-label="check.label" :aria-busy="findings === null || mine || undefined" class="flex min-w-0 flex-col items-start gap-3">
    <Button v-if="alone" data-checks-back size="sm" variant="ghost" class="-ms-3" @click="emit('back')"><span aria-hidden="true">‹</span> All checks</Button>
    <div>
      <h2 tabindex="-1" class="text-base font-semibold outline-none">{{ check.label }}<span v-if="result.slow" class="text-xs font-normal text-amber-800 dark:text-amber-300">{{ " slow" }}</span></h2>
      <p class="text-muted-foreground">{{ check.asks }}</p>
    </div>
    <div>
      <p data-check-said class="font-semibold">{{ result.said ?? "Not run yet." }}</p>
      <p v-if="result.stale" data-check-old class="text-xs text-amber-700 dark:text-amber-300">older than the draft</p>
    </div>
    <template v-if="result.needs">
      <p data-check-needs>{{ result.needs }}</p>
      <RunsView :runs="[check.run]" :fixed="fixed" :title="check.label" @wrote="emit('wrote')" />
    </template>
    <FindingsTable v-if="findings?.length" :findings="findings" :finds="check.finds" class="w-full" />
    <p v-if="problem" role="alert" class="text-destructive">{{ problem }}</p>
    <div v-if="!result.needs" class="flex flex-wrap items-center gap-2">
      <Button data-check-run size="sm" variant="outline" class="aria-disabled:opacity-50" :disabled="runs.running !== null && !mine" :aria-disabled="mine || undefined" @click="press">{{ mine ? "Running…" : result.said === null ? "Run" : "Run again" }}</Button>
      <DownloadMenu v-if="Object.keys(result.files).length" :name="check.label" :files="result.files" @failed="undownloaded = writeProblem($event, 'file')" />
      <span v-if="result.modified" data-check-age :title="timeOf(result.modified)" class="text-muted-foreground text-xs">{{ ageOf(result.modified) }}</span>
    </div>
    <details v-if="!result.needs" data-check-more class="w-full" @toggle="more = ($event.target as HTMLDetailsElement).open">
      <summary class="text-muted-foreground w-fit cursor-pointer">More</summary>
      <fieldset v-if="more" :disabled="runs.running !== null" class="mt-2">
        <RunsView ask-first :runs="CHECK_RUNS[check.aid]!" :fixed="fixed" :preset="baseline" :labels="labels" :title="check.label" @wrote="emit('wrote')" />
      </fieldset>
    </details>
  </section>
</template>
