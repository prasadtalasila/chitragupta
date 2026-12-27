<script setup lang="ts">
import { nextTick, ref, watch } from "vue";

import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useOpener } from "@/versions/opener";

import PaperPicker from "./PaperPicker.vue";
import type { Pick } from "./picks";

const open = defineModel<boolean>("open", { required: true });
const props = defineProps<{ start: readonly Pick[]; unknown: boolean }>();
const emit = defineEmits<{ measure: [picks: Pick[]] }>();
const { opened, closed } = useOpener();
const picks = ref<Pick[]>([]);
const picker = ref<InstanceType<typeof PaperPicker> | null>(null);

watch(open, (shown) => shown && (picks.value = [...props.start]), { immediate: true });

function focusSearch(event: Event): void {
  opened();
  event.preventDefault();
  picker.value!.focus();
}

// The confirmation opens next, and two dialogs at once would both hold focus.
async function measure(): Promise<void> {
  const chosen = picks.value;
  open.value = false;
  await nextTick();
  emit("measure", chosen);
}
</script>

<template>
  <Dialog v-model:open="open">
    <DialogContent class="max-h-[calc(100dvh-1rem)] overflow-y-auto sm:max-w-3xl" @open-auto-focus="focusSearch" @close-auto-focus="closed">
      <DialogHeader>
        <DialogTitle>Papers to write like</DialogTitle>
        <DialogDescription>Press a name to add it. Its ✕ removes it again. A paper chosen twice counts once.</DialogDescription>
      </DialogHeader>
      <PaperPicker ref="picker" v-model="picks" :unknown="unknown">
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
