<script setup lang="ts">
import { ref, watch } from "vue";
import { useRouter } from "vue-router";

import { noticeOf } from "@/agent/problems";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useAgentStore } from "@/stores/agent";

const open = defineModel<boolean>("open", { required: true });
const props = defineProps<{ draft: string; title: string }>();
const agent = useAgentStore();
const router = useRouter();
const problem = ref("");
const binding = ref(false);

watch(open, () => (problem.value = ""));

function go(edit = false): void {
  open.value = false;
  void router.push({ path: `/draft/${props.draft}`, query: { mode: edit ? "edit" : "read" } });
}

// A refused bind keeps the dialog open with the server's own words.
async function bind(): Promise<void> {
  binding.value = true;
  const refused = await agent.claim(props.draft);
  binding.value = false;
  if (refused) problem.value = noticeOf(refused);
  else go();
}
</script>

<template>
  <Dialog v-model:open="open">
    <DialogContent>
      <DialogHeader>
        <DialogTitle>Open {{ title }}</DialogTitle>
        <DialogDescription>Let the agent write it, read it, or edit it yourself.</DialogDescription>
      </DialogHeader>
      <p role="alert" class="text-destructive text-sm">{{ problem }}</p>
      <DialogFooter>
        <Button :aria-busy="binding || undefined" @click="bind">Agent</Button>
        <Button variant="outline" @click="go()">Read</Button>
        <Button variant="outline" @click="go(true)">Edit</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
