<script setup lang="ts">
import { ref, watch } from "vue";

import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";

import { useOpener } from "./opener";

const open = defineModel<boolean>("open", { required: true });
const emit = defineEmits<{ go: [rendered: boolean] }>();
const rendered = ref(false);
const { opened, closed } = useOpener();

function focusCancel(event: Event): void {
  opened();
  event.preventDefault();
  document.querySelector<HTMLElement>("[data-everything-cancel]")!.focus();
}

function go(): void {
  open.value = false;
  emit("go", rendered.value);
}

watch(open, (shown) => {
  if (shown) rendered.value = false;
});
</script>

<template>
  <Dialog v-model:open="open">
    <DialogContent data-everything @open-auto-focus="focusCancel" @close-auto-focus="closed">
      <DialogHeader>
        <DialogTitle>Back up everything</DialogTitle>
        <DialogDescription>This puts the draft and all its versions in one new file, in the project folder.</DialogDescription>
      </DialogHeader>
      <label class="flex min-h-11 items-center gap-2 text-sm">
        <!-- The label is the touch target, so the narrow tier's 44px inputs do not apply to the box. -->
        <input v-model="rendered" type="checkbox" class="size-4 min-h-4! min-w-4! shrink-0" />
        Include the rendered PDFs (large)
      </label>
      <DialogFooter>
        <DialogClose as-child>
          <Button variant="outline" data-everything-cancel>Cancel</Button>
        </DialogClose>
        <Button data-everything-go @click="go">Back up</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
