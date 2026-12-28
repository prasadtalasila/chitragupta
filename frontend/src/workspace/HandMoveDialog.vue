<script setup lang="ts">
import { defineAsyncComponent } from "vue";

import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import DraftName from "@/drafts/DraftName.vue";

const SaveFirstDialog = defineAsyncComponent(() => import("./SaveFirstDialog.vue"));

const open = defineModel<boolean>("open", { required: true });
// `unsaved`: what must be saved before the draft is handed over.
const unsaved = defineModel<(string | null)[]>("unsaved", { required: true });
defineProps<{ draft: string; bound: string | null }>();
const emit = defineEmits<{ confirm: []; saved: [] }>();
</script>

<template>
  <SaveFirstDialog v-if="unsaved.length" :draft="draft" :files="unsaved" @close="unsaved = []" @saved="emit('saved')" />
  <Dialog v-model:open="open">
    <DialogContent>
      <DialogHeader>
        <DialogTitle>Hand this draft to the agent?</DialogTitle>
        <DialogDescription>
          The agent writes <DraftName v-if="bound" :draft="bound" /> now. It will write <DraftName :draft="draft" /> instead, and may no longer write
          <DraftName v-if="bound" :draft="bound" />.
        </DialogDescription>
      </DialogHeader>
      <DialogFooter>
        <DialogClose as-child><Button variant="outline">Cancel</Button></DialogClose>
        <Button data-move-grant @click="emit('confirm')">Hand to agent</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
