<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import DraftName from "@/drafts/DraftName.vue";

const open = defineModel<boolean>("open", { required: true });
defineProps<{ draft: string; bound: string | null }>();
const emit = defineEmits<{ confirm: [] }>();
</script>

<template>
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
