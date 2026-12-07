<script setup lang="ts">
import { ref } from "vue";

import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";

// `what`: the file by its name, or the draft by its title.
defineProps<{ what: string }>();
const emit = defineEmits<{ discard: [] }>();
const asking = ref(false);

function discard(): void {
  asking.value = false;
  emit("discard");
}
</script>

<template>
  <Button variant="outline" size="sm" data-discard @click="asking = true"><slot>Discard</slot></Button>
  <Dialog v-model:open="asking">
    <DialogContent data-confirm-discard>
      <DialogHeader>
        <DialogTitle>Discard unsaved changes</DialogTitle>
        <DialogDescription>Discard your unsaved changes to {{ what }}?</DialogDescription>
      </DialogHeader>
      <DialogFooter>
        <DialogClose as-child>
          <Button variant="outline" data-discard-cancel>Cancel</Button>
        </DialogClose>
        <Button variant="destructive" data-discard-confirm @click="discard">Discard</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
