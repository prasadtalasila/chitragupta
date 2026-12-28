<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from "vue";
import { useRouter } from "vue-router";

import { noticeOf } from "@/agent/problems";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { unsavedFiles } from "@/editor/unsaved";
import { draftLocation } from "@/lib/draftUrls";
import { useAgentStore } from "@/stores/agent";

const SaveFirstDialog = defineAsyncComponent(() => import("@/workspace/SaveFirstDialog.vue"));

const open = defineModel<boolean>("open", { required: true });
const props = defineProps<{ draft: string; title: string }>();
const agent = useAgentStore();
const router = useRouter();
const problem = ref("");
const why = computed(() => agent.cannotHand ?? (agent.session ? null : "The agent is not connected."));
const binding = ref(false);
const unsaved = ref<(string | null)[]>([]);

watch(open, () => (problem.value = ""));

async function go(edit = false): Promise<void> {
  open.value = false;
  void router.push(await draftLocation(props.draft, { mode: edit ? "edit" : "read" }));
}

// A refused bind keeps the dialog open with the server's own words.
async function bind(): Promise<void> {
  unsaved.value = unsavedFiles(props.draft);
  if (unsaved.value.length) return;
  binding.value = true;
  const refused = await agent.claim(props.draft);
  binding.value = false;
  if (refused) problem.value = noticeOf(refused);
  else await go();
}
</script>

<template>
  <SaveFirstDialog v-if="unsaved.length" :draft="draft" :files="unsaved" @close="unsaved = []" @saved="bind" />
  <Dialog v-model:open="open">
    <DialogContent>
      <DialogHeader>
        <DialogTitle>Open {{ title }}</DialogTitle>
        <DialogDescription>Let the agent write it, read it, or edit it yourself.</DialogDescription>
      </DialogHeader>
      <p role="alert" class="text-destructive text-sm">{{ problem }}</p>
      <p v-if="why" id="bind-waits" class="text-muted-foreground text-sm">{{ why }}</p>
      <DialogFooter>
        <Button :disabled="!agent.canHand" :aria-busy="binding || undefined" :aria-describedby="why ? 'bind-waits' : undefined" @click="bind">Agent</Button>
        <Button variant="outline" @click="go()">Read</Button>
        <Button variant="outline" @click="go(true)">Edit</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
