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

function go(): void {
  open.value = false;
  void router.push(`/draft/${props.draft}`);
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
        <DialogDescription><span class="break-all">{{ draft }}</span>. Let the agent write this draft, or open it to read.</DialogDescription>
      </DialogHeader>
      <p role="alert" class="text-destructive text-sm">{{ problem }}</p>
      <DialogFooter>
        <Button variant="outline" @click="go">Open read-only</Button>
        <Button class="h-auto min-h-9 text-left break-all whitespace-normal" :aria-busy="binding || undefined" @click="bind">Let the agent write {{ title }}</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
