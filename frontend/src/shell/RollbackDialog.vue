<script setup lang="ts">
import DraftName from "@/drafts/DraftName.vue";
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useAgentStore } from "@/stores/agent";

const open = defineModel<boolean>("open", { required: true });
const emit = defineEmits<{ closed: [] }>();

const agent = useAgentStore();
const binding = computed(() => agent.holding === null ? null : agent.session!.binding);

// The server refuses these too; a background subagent only it can see, so its 409 is shown as sent.
const blocked = computed(() => {
  if (!binding.value) return "No draft is bound now.";
  if (binding.value.new) {
    return "This draft did not exist when you let the agent write it, so there is nothing to roll back to. Its own mark-revision snapshots are its history.";
  }
  if (agent.running) return "A turn is running: wait for it to end, or stop it.";
  if (agent.waiting) return "The agent is waiting for your answer to a card: answer it first.";
  return null;
});

async function confirm(): Promise<void> {
  if (await agent.rollBack()) open.value = false;
}

function closing(event: Event): void {
  event.preventDefault();
  agent.rollbackNotice = null;
  emit("closed");
}
</script>

<template>
  <Dialog v-model:open="open">
    <DialogContent @close-auto-focus="closing">
      <DialogHeader>
        <DialogTitle>Roll back the draft?</DialogTitle>
        <DialogDescription>
          This puts back <DraftName v-if="binding" :draft="binding.draft" />, its figures and its dossier as they were when
          you let the agent write it. What they hold now is saved as a snapshot first, and files made since are left. The
          agent is not told.
        </DialogDescription>
      </DialogHeader>
      <p v-if="blocked" id="rollback-blocked">{{ blocked }}</p>
      <p v-if="agent.rollbackNotice" role="alert">{{ agent.rollbackNotice }}</p>
      <DialogFooter>
        <DialogClose as-child>
          <Button variant="outline">Cancel</Button>
        </DialogClose>
        <Button
          variant="outline"
          :disabled="blocked !== null || agent.rolling"
          :aria-describedby="blocked ? 'rollback-blocked' : undefined"
          @click="confirm"
        >Roll back</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
