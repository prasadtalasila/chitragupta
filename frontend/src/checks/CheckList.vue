<script setup lang="ts">
import { computed } from "vue";

import type { CheckResult, OtherReport } from "@/api/generated/review/results";
import { Button } from "@/components/ui/button";

import { kindLabel, QUESTIONS, waitFor } from "./questions";
import type { CheckRuns } from "./runs";

const ROW = "group hover:bg-accent aria-[current]:bg-accent flex w-full items-baseline gap-1.5 rounded-md px-2 py-1 text-start aria-[current]:font-semibold";

const props = defineProps<{ checks: readonly CheckResult[]; others: readonly OtherReport[]; current: string | null; runs: CheckRuns }>();
const emit = defineEmits<{ choose: [aid: string]; all: []; stop: [] }>();

const groups = computed(() =>
  QUESTIONS.map((group) => ({ ...group, checks: group.checks.flatMap((each) => props.checks.filter((found) => found.aid === each.aid).map((found) => ({ ...found, label: each.label, left: found.needs ?? each.left }))) })).filter((group) => group.checks.length),
);
const stopping = computed(() => props.runs.several && props.runs.stopped);
const button = computed(() => (stopping.value ? "Stopping…" : props.runs.several ? "Stop" : "Run all but slow"));

// One check runs by itself: it is stopped beside its own Run.
const blocked = computed(() => (props.runs.running === null || props.runs.several ? null : waitFor(props.runs.running, false)));

function press(): void {
  if (stopping.value) return;
  if (props.runs.several) emit("stop");
  else emit("all");
}
</script>

<template>
  <nav aria-label="Checks" class="flex flex-col gap-3">
    <section v-for="group in groups" :key="group.asks" data-checks-group class="flex flex-col gap-0.5">
      <h2 class="text-muted-foreground px-2 text-xs">{{ group.asks }}</h2>
      <ul>
        <li v-for="check in group.checks" :key="check.aid">
          <button
            type="button"
            :data-check="check.aid"
            :aria-current="check.aid === current || undefined"
            :class="ROW"
            @click="emit('choose', check.aid)"
          >
            {{ check.label }}
            <span v-if="check.slow" class="text-xs font-normal text-amber-800 dark:text-amber-300">{{ " slow" }}</span>
            <span v-if="runs.running === check.aid" class="text-xs font-normal">{{ " running" }}</span>
            <span v-else-if="runs.problems[check.aid]" class="text-destructive text-xs font-normal">{{ " failed" }}</span>
            <span v-else-if="check.stale" class="text-xs font-normal text-amber-700 dark:text-amber-300">{{ " old" }}</span>
            <span v-else-if="check.said === null" class="text-muted-foreground group-hover:text-accent-foreground group-aria-[current]:text-accent-foreground text-xs font-normal">{{ " not run" }}</span>
          </button>
          <p v-if="runs.told && check.left" data-check-left class="text-muted-foreground px-2 pb-1 text-xs">{{ check.left }}</p>
        </li>
      </ul>
    </section>
    <section v-if="others.length" data-checks-others class="flex flex-col gap-0.5">
      <h2 class="text-muted-foreground px-2 text-xs">Other reports</h2>
      <ul>
        <li v-for="report in others" :key="report.kind">
          <button type="button" :data-check="report.kind" :aria-current="report.kind === current || undefined" :class="ROW" @click="emit('choose', report.kind)">
            {{ kindLabel(report.kind) }}
            <span v-if="report.stale" class="text-xs font-normal text-amber-700 dark:text-amber-300">{{ " old" }}</span>
          </button>
        </li>
      </ul>
    </section>
    <Button data-checks-all size="sm" variant="outline" class="self-start aria-disabled:opacity-50" :disabled="blocked !== null" :aria-describedby="blocked ? 'checks-wait' : undefined" :aria-disabled="stopping || undefined" @click="press">{{ button }}</Button>
    <p v-if="blocked" id="checks-wait" class="text-muted-foreground px-2 text-xs">{{ blocked }}</p>
  </nav>
</template>
