<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import type { Destructive } from "@/jobs/options";
import type { Listed } from "@/jobs/reduce";

const open = defineModel<boolean>("open", { required: true });
defineProps<{ options: Destructive[]; stale: Listed[] | null }>();
const emit = defineEmits<{ confirm: [] }>();

function focusCancel(event: Event): void {
  event.preventDefault();
  document.querySelector<HTMLElement>("[data-cancel]")?.focus();
}

function confirm(): void {
  open.value = false;
  emit("confirm");
}
</script>

<!-- Focus starts on Cancel; only Confirm and start sends anything. -->
<template>
  <Dialog v-model:open="open">
    <DialogContent @open-auto-focus="focusCancel">
      <DialogHeader>
        <DialogTitle>Start this sync?</DialogTitle>
        <DialogDescription>It removes papers from your corpus.</DialogDescription>
      </DialogHeader>
      <section v-if="options.includes('remove_stale')" data-confirm-option="remove_stale" class="space-y-1 text-sm">
        <h3 class="font-semibold">Remove papers no longer in the bibliography</h3>
        <p>Papers whose citekeys are no longer in your bibliography are removed from All papers. Their parsed text stays on disk.</p>
        <template v-if="stale !== null">
          <p v-if="!stale.length">The last sync in this webapp found no stale papers.</p>
          <template v-else>
            <p>The last sync in this webapp found these stale:</p>
            <ul class="list-disc ps-5">
              <li v-for="found in stale" :key="found.citekey">{{ found.citekey }}</li>
            </ul>
          </template>
        </template>
        <p v-else>Run a sync without this option first to see which papers are stale.</p>
      </section>
      <section v-if="options.includes('reparse')" data-confirm-option="reparse" class="space-y-1 text-sm">
        <h3 class="font-semibold">Re-parse every PDF</h3>
        <p>Every PDF is parsed again and its parsed text rewritten. This takes about as long as the first sync.</p>
      </section>
      <DialogFooter>
        <DialogClose as-child>
          <Button variant="outline" data-cancel>Cancel</Button>
        </DialogClose>
        <Button @click="confirm">Confirm and start</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
