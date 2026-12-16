<script setup lang="ts">
import { computed, inject } from "vue";

import { took } from "@/cards/sources/labels";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";

import { COVERAGE } from "./context";

const REPORT = { missing: "Coverage report: none yet", stale: "Coverage report: out of date", current: "Coverage report: current" };

const coverage = inject(COVERAGE)!;
const found = computed(() => coverage.payload);
const running = computed(() => coverage.running || Boolean(found.value?.coverage_running));
</script>

<template>
  <div data-coverage-header class="flex flex-col gap-1 text-xs">
    <p v-if="found && !found.recorded_queries" class="text-muted-foreground">Coverage: this draft has no recorded queries in retrieval.md, and none is made up.</p>
    <div v-else-if="found" class="flex flex-wrap items-center gap-1.5">
      <span data-coverage-report>{{ REPORT[found.report] }}</span>
      <span v-if="running" role="status" class="text-muted-foreground">· coverage is running in the background…</span>
      <Button v-else-if="found.report !== 'current'" size="xs" variant="outline" class="ms-auto" @click="coverage.asking = true">Run coverage…</Button>
    </div>
    <p v-if="coverage.problem" role="alert" class="text-destructive">{{ coverage.problem }}</p>
    <p v-if="coverage.rejected" role="status" data-rejected-toast class="bg-foreground text-background self-end rounded-md px-2 py-1">
      Rejected {{ coverage.rejected.row.citekey }} · written to rejected.md ·
      <button type="button" class="underline underline-offset-2" :disabled="coverage.busy" @click="coverage.undo()">Undo</button> ·
      <button type="button" class="underline underline-offset-2" @click="coverage.addReason()">Add reason</button>
    </p>
  </div>
  <Dialog :open="coverage.asking" @update:open="coverage.asking = $event">
    <DialogContent data-run-coverage>
      <DialogHeader>
        <DialogTitle>Run coverage?</DialogTitle>
        <DialogDescription>
          It searches the corpus again with this draft's <strong>{{ found?.recorded_queries }} recorded queries</strong>.
        </DialogDescription>
      </DialogHeader>
      <ul class="list-disc ps-5 text-sm">
        <li v-if="found?.last_seconds != null">The last run on this draft took <strong>{{ took(found.last_seconds) }}</strong>; expect about the same.</li>
        <li v-else>It can take a minute on a large draft.</li>
        <li>It runs in the background. You can keep editing; cards update when it finishes.</li>
      </ul>
      <DialogFooter>
        <DialogClose as-child><Button variant="outline">Cancel</Button></DialogClose>
        <Button data-run-coverage-go @click="coverage.run()">Run coverage</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
