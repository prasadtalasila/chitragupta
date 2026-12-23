<script setup lang="ts">
import { computed, inject } from "vue";

import { BACK_TO_FILTERS } from "@/cards/focus";
import { took } from "@/cards/sources/labels";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";

import { VERBATIM } from "./context";

const verbatim = inject(VERBATIM)!;
const backToFilters = inject(BACK_TO_FILTERS)!;
const seconds = computed(() => verbatim.payload?.restatements.seconds ?? null);
</script>

<template>
  <div v-if="verbatim.problem || verbatim.accepting || verbatim.accepted" data-verbatim-messages class="flex flex-col gap-1">
    <p v-if="verbatim.problem" class="text-destructive">
      <span role="alert">{{ verbatim.problem }}</span> ·
      <button type="button" class="underline underline-offset-2" @click="verbatim.dismiss()">Dismiss</button>
    </p>
    <p v-if="verbatim.accepting" role="status" data-verbatim-accepting class="text-muted-foreground">Accepting the passage at line {{ verbatim.accepting.line }}…</p>
    <p v-if="verbatim.accepted" role="status" data-verbatim-toast class="bg-accent rounded px-2 py-1">
      Accepted the passage at line {{ verbatim.accepted.line }} ·
      <button type="button" class="underline underline-offset-2" :disabled="verbatim.busy" @click="verbatim.undo()">Undo</button>
    </p>
  </div>
  <Dialog :open="verbatim.asking" @update:open="verbatim.asking = $event">
    <DialogContent data-run-verbatim @close-auto-focus="backToFilters">
      <DialogHeader>
        <DialogTitle>Run the full verbatim check?</DialogTitle>
        <DialogDescription>
          It also looks for passages that restate a paper in other words, which the check after each save does not.
        </DialogDescription>
      </DialogHeader>
      <ul class="list-disc ps-5 text-sm">
        <li v-if="seconds !== null">The last run on this draft took <strong>{{ took(seconds) }}</strong>; expect about the same.</li>
        <li v-else>It can take several minutes.</li>
        <li>It runs in the background. You can keep editing; cards update when it finishes.</li>
        <li>It needs the <code>enrich</code> extra and an enriched corpus.</li>
      </ul>
      <DialogFooter>
        <DialogClose as-child><Button variant="outline">Cancel</Button></DialogClose>
        <Button data-run-verbatim-go @click="verbatim.run()">Run verbatim</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
