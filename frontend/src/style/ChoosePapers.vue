<script setup lang="ts">
import { nextTick, ref, watch } from "vue";

import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";

import PaperPicker from "./PaperPicker.vue";
import type { Pick } from "./picks";

// The choices while it is open; null: it is closed.
const picks = defineModel<Pick[] | null>({ required: true });
defineProps<{ unknown: boolean }>();
const emit = defineEmits<{ measure: [picks: Pick[]] }>();
// What it still draws as it closes.
const shown = ref<Pick[]>([]);
const picker = ref<InstanceType<typeof PaperPicker> | null>(null);

watch(picks, (now) => now && (shown.value = now), { immediate: true });

function focusSearch(event: Event): void {
  event.preventDefault();
  picker.value!.focus();
}

// By name: a page laid out anew has another button than the one that opened it. Not from a dialog opened next.
function closed(event: Event): void {
  event.preventDefault();
  const at = document.activeElement;
  if (at === document.body || (event.target as Element).contains(at)) document.querySelector<HTMLElement>("[data-choose-papers]")?.focus();
}

// The confirmation opens next, and two dialogs at once would both hold focus.
async function measure(): Promise<void> {
  const chosen = shown.value;
  picks.value = null;
  await nextTick();
  emit("measure", chosen);
}
</script>

<template>
  <Dialog :open="picks !== null" @update:open="picks = null">
    <DialogContent class="max-h-[calc(100dvh-1rem)] overflow-y-auto sm:max-w-3xl" @open-auto-focus="focusSearch" @close-auto-focus="closed">
      <DialogHeader>
        <DialogTitle>Papers to write like</DialogTitle>
        <DialogDescription>Press a name to add it. Its ✕ removes it again. A paper chosen twice counts once.</DialogDescription>
      </DialogHeader>
      <PaperPicker ref="picker" :model-value="shown" :unknown="unknown" @update:model-value="picks = $event">
        <template #actions="{ blocked }">
          <p v-if="blocked" id="measure-why" data-measure-why class="text-muted-foreground text-xs">{{ blocked }}</p>
          <div class="flex gap-2">
            <DialogClose as-child><Button variant="outline">Cancel</Button></DialogClose>
            <Button data-measure :disabled="blocked !== null" :aria-describedby="blocked ? 'measure-why' : undefined" @click="measure">Measure</Button>
          </div>
        </template>
      </PaperPicker>
    </DialogContent>
  </Dialog>
</template>
