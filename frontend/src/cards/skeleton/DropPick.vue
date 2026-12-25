<script setup lang="ts">
import { computed, ref } from "vue";

import { writeProblem } from "@/api/problems";
import { DROP_PICK, dropPick } from "@/api/skeleton";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useConsoleStore } from "@/stores/console";

import type { PickItem } from "./context";

// Its own confirmation and not ConfirmWrite: the skeleton's line is in the open text, which the server cannot show.
const props = defineProps<{ draft: string; item: PickItem }>();
const emit = defineEmits<{ close: []; dropped: [prunable: boolean] }>();
const pick = computed(() => props.item.pick);
const body = computed(() => ({ draft: props.draft, heading: pick.value.heading, citekey: pick.value.citekey, digest: pick.value.digest }));
const said = ref<{ line: string; expect: string } | null>(null);
const busy = ref(false);
const problem = ref<string | null>(null);

async function ask(): Promise<void> {
  try {
    const { askConfirm } = await import("@/api/authored");
    const { details, expect } = await askConfirm(DROP_PICK, body.value);
    said.value = { line: details[0]!, expect };
  } catch (error) {
    problem.value = writeProblem(error);
  }
}
void ask();

async function go(): Promise<void> {
  busy.value = true;
  problem.value = null;
  try {
    const payload = await dropPick(body.value, said.value!.expect);
    useConsoleStore().payload(payload, false);
    emit("dropped", payload.prunable);
  } catch (error) {
    useConsoleStore().refused("draft dossier drop-pick", error, false);
    problem.value = writeProblem(error);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <Dialog open @update:open="busy || emit('close')">
    <DialogContent data-drop-pick>
      <DialogHeader>
        <DialogTitle>Drop this pick?</DialogTitle>
        <DialogDescription as-child>
          <div class="flex flex-col gap-0.5">
            <p class="text-foreground">“{{ pick.words }}”</p>
            <p>{{ pick.citekey }}<template v-if="pick.page !== null">, p. {{ pick.page }}</template> · section “{{ pick.heading }}”</p>
          </div>
        </DialogDescription>
      </DialogHeader>
      <dl class="bg-muted/50 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 rounded-md border p-2 font-mono text-xs break-words">
        <dt>outline.md</dt>
        <dd data-outline-line class="min-w-0">{{ said?.line ?? "reading…" }}</dd>
        <dt>skeleton</dt>
        <dd data-skeleton-line class="min-w-0">Unused pick: {{ item.entry.text }}</dd>
      </dl>
      <p class="text-muted-foreground text-sm">
        outline.md changes now. The skeleton's line goes from the open text and is saved with it. The paper stays in your library, and other picks from it stay.
      </p>
      <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
      <DialogFooter>
        <DialogClose as-child><Button variant="outline">Cancel</Button></DialogClose>
        <Button data-drop-go :disabled="!said || busy" @click="go">Drop from both</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
