<script setup lang="ts">
import { computed, defineAsyncComponent, inject } from "vue";

import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";

import { SOURCES } from "./context";
import { ageOf, took } from "./labels";

// Loaded on the first See source: the paper reader stays out of the draft workspace's own chunk.
const SourceOverlay = defineAsyncComponent(() => import("@/paper/SourceOverlay.vue"));
const sources = inject(SOURCES)!;
const found = computed(() => sources.payload);
const unchecked = computed(() => !found.value || found.value.provenance_report === "missing");
const report = computed(() => {
  const payload = found.value!;
  if (payload.support_modified === null) return "Support report: none yet";
  return `Support report: ${ageOf(payload.support_modified, Date.now())}, ${payload.changed_since_support} sentences changed since`;
});
</script>

<template>
  <div data-sources-header class="flex flex-col gap-1 text-xs">
    <p v-if="unchecked && sources.checking" role="status">checking sources…</p>
    <div v-else-if="found" class="flex flex-wrap items-center gap-1.5">
      <span data-support-report>{{ report }}</span>
      <span v-if="sources.running" role="status" class="text-muted-foreground">· support is running in the background…</span>
      <Button v-else size="xs" variant="outline" class="ms-auto" @click="sources.asking = true">Run support…</Button>
    </div>
    <p v-if="sources.problem" role="alert" class="text-destructive">{{ sources.problem }}</p>
    <p v-if="sources.accepted" role="status" data-accepted-toast class="bg-foreground text-background self-end rounded-md px-2 py-1">
      Accepted {{ sources.accepted.citekey }} · line {{ sources.accepted.line }} ·
      <button type="button" class="underline underline-offset-2" :disabled="sources.busy" @click="sources.undo()">Undo</button>
    </p>
  </div>
  <SourceOverlay v-if="sources.seeing" :card="sources.seeing.card" :other="sources.seeing.other" @close="sources.seeing = null" />
  <Dialog :open="sources.asking" @update:open="sources.asking = $event">
    <DialogContent data-run-support>
      <DialogHeader>
        <DialogTitle>Run the support check?</DialogTitle>
        <DialogDescription>
          It scores all <strong>{{ found?.citations }} citations</strong> in this draft with an entailment model.
        </DialogDescription>
      </DialogHeader>
      <ul class="list-disc ps-5 text-sm">
        <li v-if="found?.support_seconds != null">The last run on this draft took <strong>{{ took(found.support_seconds) }}</strong>; expect about the same.</li>
        <li v-else>It can take several minutes.</li>
        <li>It runs in the background. You can keep editing; cards update when it finishes.</li>
        <li>It needs the <code>enrich</code> extra.</li>
      </ul>
      <DialogFooter>
        <DialogClose as-child><Button variant="outline">Cancel</Button></DialogClose>
        <Button data-run-support-go @click="sources.support()">Run support</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
