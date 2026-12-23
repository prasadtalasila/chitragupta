<script setup lang="ts">
import { computed, inject } from "vue";

import { BACK_TO_FILTERS } from "@/cards/focus";

import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";

import { SOURCES } from "./context";
import { took } from "./labels";

const sources = inject(SOURCES)!;
const backToFilters = inject(BACK_TO_FILTERS)!;
const found = computed(() => sources.payload);
</script>

<template>
  <div v-if="sources.problem || sources.accepted" data-sources-messages class="flex flex-col gap-1">
    <p v-if="sources.problem" class="text-destructive">
      <span role="alert">{{ sources.problem }}</span> ·
      <button type="button" class="underline underline-offset-2" @click="sources.dismiss()">Dismiss</button>
    </p>
    <p v-if="sources.accepted" role="status" data-accepted-toast class="bg-accent rounded px-2 py-1">
      Accepted {{ sources.accepted.citekey }} · line {{ sources.accepted.line }} ·
      <button type="button" class="underline underline-offset-2" :disabled="sources.busy" @click="sources.undo()">Undo</button>
    </p>
  </div>
  <Dialog :open="sources.asking" @update:open="sources.asking = $event">
    <DialogContent data-run-support @close-auto-focus="backToFilters">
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
